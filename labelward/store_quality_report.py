"""Whole-batch quality report computation."""

import io
from collections import Counter
from collections.abc import Sequence

from .csv_writer import csv_writer
from .quality_profile_csv import quality_profile_csv
from .store_batches_types import BatchRow, ItemRow
from .store_common import StoreError, _csv_cell
from .store_quality_agreement import (
    AcceptedSingleRow,
    AdjudicationRow,
    AssignmentRow,
    CancelledRow,
    ExclusionRow,
    HistoryRow,
    ItemStateRow,
    SubmissionRow,
)
from .store_quality_base import StoreQualityBaseMixin
from .store_quality_types import (
    AdjudicationEntryRow,
    QualityReportRow,
    ReworkRow,
    SingleLabeledTaskRow,
    adjudication_row,
    assignment_row,
    cancelled_row,
    history_row,
    rework_row,
)
from .store_work_submit import SubmissionRow as _StoredSubmissionRow


class StoreQualityReportMixin(StoreQualityBaseMixin):
    def _item_states(
        self, batch: BatchRow, items: Sequence[ItemRow]
    ) -> list[ItemStateRow]:
        """item_state for a whole batch with a fixed number of queries.

        At 50,000 labels the per-task loader issued ~12 queries per
        task; agreement and reports must stay usable at that size.
        Same state shape as item_state.
        """
        batch_id = batch["id"]
        assignments_by_item: dict[int, list[AssignmentRow]] = {}
        assignment_by_id: dict[int, AssignmentRow] = {}
        for row in self.db.execute(
            "SELECT a.*, l.name AS labeler_name FROM assignments a "
            "JOIN labelers l ON l.id = a.labeler_id "
            "WHERE a.batch_id = ? ORDER BY a.id",
            (batch_id,),
        ):
            assignment = assignment_row(row)
            assignments_by_item.setdefault(assignment["item_id"], []).append(assignment)
            assignment_by_id[assignment["id"]] = assignment
        stored_by_assignment: dict[int, _StoredSubmissionRow] = {}
        for row in self.db.execute(
            "SELECT s.* FROM submissions s "
            "JOIN assignments a ON a.id = s.assignment_id "
            "WHERE a.batch_id = ?",
            (batch_id,),
        ):
            stored = self._submission_dict(row)
            stored_by_assignment[stored["assignment_id"]] = stored
        history_by_submission: dict[int, list[HistoryRow]] = {}
        for row in self.db.execute(
            "SELECT h.* FROM submission_history h "
            "JOIN submissions s ON s.id = h.submission_id "
            "JOIN assignments a ON a.id = s.assignment_id "
            "WHERE a.batch_id = ? ORDER BY h.id",
            (batch_id,),
        ):
            entry = history_row(row)
            history_by_submission.setdefault(entry["submission_id"], []).append(entry)
        for assignment in assignment_by_id.values():
            stored_sub = stored_by_assignment.get(assignment["id"])
            if stored_sub is None:
                continue
            history = history_by_submission.get(stored_sub["id"], [])
            first_label = history[0]["label"] if history else stored_sub["label"]
            first_annotations = (
                history[0]["annotations"] if history else stored_sub["annotations"]
            )
            submission: SubmissionRow = {
                "id": stored_sub["id"],
                "assignment_id": stored_sub["assignment_id"],
                "item_id": stored_sub["item_id"],
                "labeler_id": stored_sub["labeler_id"],
                "label": stored_sub["label"],
                "status": stored_sub["status"],
                "revision": stored_sub["revision"],
                "submitted_at": stored_sub["submitted_at"],
                "annotations": stored_sub["annotations"],
                "labeler_name": assignment["labeler_name"],
                "history": history,
                "original_label": first_label,
                "original_annotations": first_annotations,
            }
            assignment["submission"] = submission
        adjudications: dict[int, AdjudicationRow] = {}
        for row in self.db.execute(
            "SELECT ad.* FROM adjudications ad "
            "JOIN items i ON i.id = ad.item_id WHERE i.batch_id = ?",
            (batch_id,),
        ):
            adjudication = adjudication_row(row)
            adjudications[adjudication["item_id"]] = adjudication
        accepted: dict[int, AcceptedSingleRow] = {
            int(row["item_id"]): {
                "item_id": int(row["item_id"]),
                "accepted_by": str(row["accepted_by"]),
                "reason": str(row["reason"]),
                "created_at": str(row["created_at"]),
            }
            for row in self.db.execute(
                "SELECT ac.* FROM accepted_singles ac "
                "JOIN items i ON i.id = ac.item_id WHERE i.batch_id = ?",
                (batch_id,),
            )
        }
        exclusions: dict[int, ExclusionRow] = {
            int(row["item_id"]): {
                "item_id": int(row["item_id"]),
                "reason": str(row["reason"]),
                "excluded_by": str(row["excluded_by"]),
                "created_at": str(row["created_at"]),
            }
            for row in self.db.execute(
                "SELECT e.* FROM exclusions e "
                "JOIN items i ON i.id = e.item_id WHERE i.batch_id = ?",
                (batch_id,),
            )
        }
        cancelled_by_item: dict[int, list[CancelledRow]] = {}
        for row in self.db.execute(
            "SELECT c.*, l.name AS labeler_name "
            "FROM cancelled_annotations c "
            "JOIN labelers l ON l.id = c.labeler_id "
            "JOIN items i ON i.id = c.item_id WHERE i.batch_id = ?",
            (batch_id,),
        ):
            cancelled = cancelled_row(row)
            cancelled_by_item.setdefault(cancelled["item_id"], []).append(cancelled)
        states: list[ItemStateRow] = []
        for item in items:
            assignments = assignments_by_item.get(item["id"], [])
            all_submissions = [
                assignment["submission"]
                for assignment in assignments
                if assignment["submission"] is not None
            ]
            active = [s for s in all_submissions if s["status"] == "active"]
            open_assignments = [
                a for a in assignments if a["status"] in ("pending", "rework")
            ]
            adj_row = adjudications.get(item["id"])
            accepted_row = accepted.get(item["id"])
            current_submissions = [
                s for s in all_submissions if s["status"] != "withdrawn"
            ]
            final, no_final_reason = self._final_label(
                current_submissions,
                open_assignments,
                adj_row,
                accepted_row,
                batch["task_type"],
            )
            states.append(
                {
                    "item": item,
                    "assignments": assignments,
                    "active_submissions": active,
                    "all_submissions": all_submissions,
                    "open_assignments": open_assignments,
                    "adjudication": adj_row,
                    "accepted_single": accepted_row,
                    "cancelled": cancelled_by_item.get(item["id"], []),
                    "exclusion": exclusions.get(item["id"]),
                    "final": final,
                    "no_final_reason": no_final_reason,
                }
            )
        return states

    def quality(self, batch_id: int) -> QualityReportRow:
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        items = self.list_items(batch_id)
        states = self._item_states(batch, items)
        labelers = {entry["id"]: entry["name"] for entry in self.list_labelers()}
        current = self._agreement(
            states,
            "active_submissions",
            "label",
            batch["task_type"],
            labelers,
            len(batch["label_set"]),
        )
        # Original answers: each labeler's first submission, before any
        # rework. Rework adds a new answer; it never overwrites these
        # numbers, and the quality report carries both states.
        original = self._agreement(
            states,
            "all_submissions",
            "original_label",
            batch["task_type"],
            labelers,
            len(batch["label_set"]),
        )
        per_labeler = self._profiles(
            states,
            "active_submissions",
            "label",
            labelers,
            batch["task_type"],
        )
        per_labeler_original = self._profiles(
            states,
            "all_submissions",
            "original_label",
            labelers,
            batch["task_type"],
        )
        final_counts: Counter[str] = Counter()
        no_final_counts: Counter[str] = Counter()
        per_label_final: Counter[str] = Counter()
        final_box_counts: Counter[str] = Counter()
        final_box_sets = 0
        final_box_provenance: Counter[str] = Counter()
        for state in states:
            if state.get("exclusion"):
                # An excluded task is counted as excluded, never as a
                # delivered final, even when its answers agreed.
                continue
            final = state["final"]
            if final:
                if batch["task_type"] == "detection":
                    # Detection finals are box sets, named separately;
                    # they never enter classification provenance/labels.
                    final_box_sets += 1
                    final_box_provenance[final["provenance"]] += 1
                else:
                    final_counts[final["provenance"]] += 1
                    if final["label"] is not None:
                        per_label_final[final["label"]] += 1
                for ann in final["annotations"]:
                    if ann.get("bbox"):
                        final_box_counts[ann["label"]] += 1
            else:
                reason = state["no_final_reason"]
                if reason is not None:
                    no_final_counts[reason] += 1
        rework_rows: list[ReworkRow] = [
            rework_row(row)
            for row in self.db.execute(
                "SELECT r.*, a.item_id, a.labeler_id, i.external_id, "
                "l.name AS labeler_name, s.label AS current_label, "
                "s.annotations_json AS current_annotations_json "
                "FROM rework_requests r "
                "JOIN assignments a ON a.id = r.assignment_id "
                "JOIN items i ON i.id = a.item_id "
                "JOIN labelers l ON l.id = a.labeler_id "
                "LEFT JOIN submissions s ON s.assignment_id = a.id "
                "WHERE a.batch_id = ? ORDER BY r.id",
                (batch_id,),
            )
        ]
        single_labeled_tasks: list[SingleLabeledTaskRow] = []
        for state in states:
            final = state["final"]
            if final and final["provenance"] == "single-labeled":
                submission = (
                    state["active_submissions"][0]
                    if state["active_submissions"]
                    else None
                )
                accepted_single = state["accepted_single"]
                single_labeled_tasks.append(
                    {
                        "external_id": state["item"]["external_id"],
                        "item_id": state["item"]["id"],
                        "final_label": final["label"],
                        "final_annotations": final["annotations"],
                        "labeler_name": (
                            submission["labeler_name"] if submission else None
                        ),
                        "accepted_by": (
                            accepted_single["accepted_by"]
                            if accepted_single
                            else final["by"]
                        ),
                        "reason": (
                            accepted_single["reason"]
                            if accepted_single
                            else final["reason"]
                        ),
                        "accepted_at": (
                            accepted_single["created_at"] if accepted_single else None
                        ),
                    }
                )
        adjudication_entries: list[AdjudicationEntryRow] = []
        for state in states:
            adjudication = state["adjudication"]
            if adjudication:
                adjudication_entries.append(
                    {
                        "external_id": state["item"]["external_id"],
                        "item_id": state["item"]["id"],
                        "id": adjudication["id"],
                        "final_label": adjudication["final_label"],
                        "reason": adjudication["reason"],
                        "adjudicator": adjudication["adjudicator"],
                        "created_at": adjudication["created_at"],
                        "updated_at": adjudication["updated_at"],
                        "final_annotations": adjudication["final_annotations"],
                    }
                )
        current_version = self.current_delivery_version(batch_id)
        report: QualityReportRow = {
            **current,
            "batch": batch,
            "instructions": self.batch_instructions(batch),
            "items_total": len(items),
            "states": states,
            "original": original,
            "per_labeler": per_labeler,
            "per_labeler_original": per_labeler_original,
            "final_counts": dict(final_counts),
            "final_total": sum(final_counts.values()),
            "no_final_counts": dict(no_final_counts),
            # Per-label final counts count tasks by their one final
            # label; a detection final is a box set, so there the
            # value is None (not computed) and the true counts are
            # the final boxes by category, beside the number of
            # final box sets decided.
            "per_label_final": (
                None
                if batch["task_type"] == "detection"
                else {
                    label: per_label_final.get(label, 0) for label in batch["label_set"]
                }
            ),
            "final_box_counts_by_label": (
                {label: final_box_counts.get(label, 0) for label in batch["label_set"]}
                if batch["task_type"] == "detection"
                else None
            ),
            "final_box_provenance": (
                dict(final_box_provenance)
                if batch["task_type"] == "detection"
                else None
            ),
            "final_box_sets_decided": (
                final_box_sets if batch["task_type"] == "detection" else None
            ),
            "rework": rework_rows,
            "open_rework": [r for r in rework_rows if not r["resolved_at"]],
            "rework_sent_back": len(rework_rows),
            "rework_reworked": sum(
                1 for r in rework_rows if r["outcome"] == "reworked"
            ),
            "rework_recalled": sum(
                1 for r in rework_rows if r["outcome"] == "recalled"
            ),
            "rework_still_open": sum(1 for r in rework_rows if r["outcome"] == "open"),
            "single_labeled_tasks": single_labeled_tasks,
            "adjudications": adjudication_entries,
            "corrections": self.list_final_corrections(batch_id),
            "delivery_versions": self.list_delivery_versions(batch_id),
            "current_delivery_version": (
                current_version["version_no"] if current_version else None
            ),
        }
        return report

    def agreement_csv(self, batch_id: int) -> str:
        """Original-answer disagreements as CSV, summary on every row.

        Reads the same quality report as the agreement screen and
        printable sheet, so the numbers cannot drift apart. With no
        disagreements one summary row still carries the measures,
        undefined rather than 0 when nothing was compared.
        """
        quality = self.quality(batch_id)
        original = quality["original"]
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "external_id",
                "content",
                "answers",
                "adjudication",
                "raw_agreed",
                "raw_compared",
                "raw_agreement",
                "alpha",
                "double_finished",
            ]
        )
        summary = [
            original["raw_agreed"],
            original["raw_compared"],
            (
                "undefined"
                if original["raw_agreement"] is None
                else f"{original['raw_agreement']:.4f}"
            ),
            ("undefined" if original["alpha"] is None else f"{original['alpha']:.4f}"),
            original["double_finished"],
        ]
        if not original["disagreements"]:
            writer.writerow(["", "", "", "no disagreements", *summary])
        for state in original["disagreements"]:
            answers = ", ".join(
                f"{sub['labeler_name']}: "
                + (
                    sub["original_label"]
                    or "; ".join(
                        f"{a['label']} {a['bbox']} {a.get('coord') or ''}"
                        for a in sub["original_annotations"]
                    )
                )
                for sub in state["all_submissions"]
            )
            adjudication = state["adjudication"]
            if adjudication:
                final = adjudication["final_label"] or "; ".join(
                    f"{a['label']} {a['bbox']} {a.get('coord') or ''}"
                    for a in adjudication["final_annotations"]
                )
                status = f"adjudicated: {final} — {adjudication['reason']}"
            else:
                status = "not adjudicated yet"
            writer.writerow(
                [
                    _csv_cell(state["item"]["external_id"]),
                    _csv_cell(state["item"]["text"] or state["item"]["image"] or ""),
                    _csv_cell(answers),
                    _csv_cell(status),
                    *summary,
                ]
            )
        return out.getvalue()

    def quality_csv(self, batch_id: int) -> str:
        """Per-labeler quality profiles as CSV, same report as screen."""
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        return quality_profile_csv(self.quality(batch_id))
