"""Task-state methods split from store_admin.py; behavior unchanged."""

import sqlite3
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .store_admin_types import AdminItemStateRow
from .store_common import StoreError
from .store_contract import StoreContract
from .store_quality_agreement import (
    AcceptedSingleRow,
    AdjudicationRow,
    AssignmentRow,
    ExclusionRow,
    FinalRow,
    SubmissionRow,
    assignment_submissions,
)
from .store_quality_types import (
    adjudication_row,
    assignment_row,
    cancelled_row,
    history_row,
)
from .store_work_submit import SubmissionRow as _StoredSubmissionRow
from .store_work_submit_types import _open_rework_row


class StoreAdminStateMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        @staticmethod
        def _submission_dict(row: sqlite3.Row) -> _StoredSubmissionRow: ...

    def item_state(self, item_id: int) -> AdminItemStateRow:
        item = self.get_item(item_id)
        assignments: list[AssignmentRow] = []
        for row in self.db.execute(
            "SELECT a.*, l.name AS labeler_name FROM assignments a "
            "JOIN labelers l ON l.id = a.labeler_id WHERE a.item_id = ? "
            "ORDER BY a.id",
            (item_id,),
        ):
            assignment = assignment_row(row)
            sub_row = self.db.execute(
                "SELECT * FROM submissions WHERE assignment_id = ?",
                (assignment["id"],),
            ).fetchone()
            if sub_row:
                stored = self._submission_dict(sub_row)
                history = [
                    history_row(r)
                    for r in self.db.execute(
                        "SELECT * FROM submission_history WHERE submission_id = ? "
                        "ORDER BY id",
                        (stored["id"],),
                    )
                ]
                # The first answer this labeler gave, before any rework.
                first_label = history[0]["label"] if history else stored["label"]
                first_annotations = (
                    history[0]["annotations"] if history else stored["annotations"]
                )
                assignment["submission"] = {
                    "id": stored["id"],
                    "assignment_id": stored["assignment_id"],
                    "item_id": stored["item_id"],
                    "labeler_id": stored["labeler_id"],
                    "label": stored["label"],
                    "status": stored["status"],
                    "revision": stored["revision"],
                    "submitted_at": stored["submitted_at"],
                    "annotations": stored["annotations"],
                    "labeler_name": assignment["labeler_name"],
                    "history": history,
                    "original_label": first_label,
                    "original_annotations": first_annotations,
                }
            rework = self.db.execute(
                "SELECT * FROM rework_requests WHERE assignment_id = ? AND "
                "resolved_at IS NULL ORDER BY id DESC LIMIT 1",
                (assignment["id"],),
            ).fetchone()
            assignment["open_rework"] = _open_rework_row(rework) if rework else None
            assignments.append(assignment)
        all_submissions, active, open_assignments = assignment_submissions(assignments)
        adjudication_row_found = self.db.execute(
            "SELECT * FROM adjudications WHERE item_id = ?", (item_id,)
        ).fetchone()
        adjudication: AdjudicationRow | None = (
            adjudication_row(adjudication_row_found) if adjudication_row_found else None
        )
        accepted_row_found = self.db.execute(
            "SELECT * FROM accepted_singles WHERE item_id = ?", (item_id,)
        ).fetchone()
        accepted_single: AcceptedSingleRow | None = (
            {
                "item_id": int(accepted_row_found["item_id"]),
                "accepted_by": str(accepted_row_found["accepted_by"]),
                "reason": str(accepted_row_found["reason"]),
                "created_at": str(accepted_row_found["created_at"]),
            }
            if accepted_row_found
            else None
        )
        exclusion_row_found = self.db.execute(
            "SELECT * FROM exclusions WHERE item_id = ?", (item_id,)
        ).fetchone()
        exclusion: ExclusionRow | None = (
            {
                "item_id": int(exclusion_row_found["item_id"]),
                "reason": str(exclusion_row_found["reason"]),
                "excluded_by": str(exclusion_row_found["excluded_by"]),
                "created_at": str(exclusion_row_found["created_at"]),
            }
            if exclusion_row_found
            else None
        )
        cancelled = [
            cancelled_row(r)
            for r in self.db.execute(
                "SELECT c.*, l.name AS labeler_name "
                "FROM cancelled_annotations c "
                "JOIN labelers l ON l.id = c.labeler_id WHERE c.item_id = ?",
                (item_id,),
            )
        ]
        current_submissions = [s for s in all_submissions if s["status"] != "withdrawn"]
        batch = self.get_batch(item["batch_id"]) if item else None
        final, no_final_reason = self._final_label(
            current_submissions,
            open_assignments,
            adjudication,
            accepted_single,
            batch["task_type"] if batch else "classification",
        )
        return {
            "item": item,
            "assignments": assignments,
            "active_submissions": active,
            "all_submissions": all_submissions,
            "open_assignments": open_assignments,
            "adjudication": adjudication,
            "accepted_single": accepted_single,
            "cancelled": cancelled,
            "exclusion": exclusion,
            "final": final,
            "no_final_reason": no_final_reason,
        }

    @staticmethod
    def _answers_equal(
        submissions: Sequence[SubmissionRow],
        annotations_key: str = "annotations",
    ) -> bool:
        if annotations_key not in ("annotations", "original_annotations"):
            raise StoreError(
                f"unknown answer set {annotations_key!r}; nothing was changed"
            )

        def signature(
            sub: SubmissionRow,
        ) -> list[tuple[str, tuple[float, ...] | None, str | None]]:
            annotations = (
                sub["original_annotations"]
                if annotations_key == "original_annotations"
                else sub["annotations"]
            )
            return sorted(
                (
                    a["label"],
                    tuple(bbox) if (bbox := a.get("bbox")) else None,
                    a.get("coord"),
                )
                for a in annotations
            )

        first = signature(submissions[0])
        return all(signature(s) == first for s in submissions[1:])

    def _final_label(
        self,
        submissions: Sequence[SubmissionRow],
        open_assignments: Sequence[AssignmentRow],
        adjudication: AdjudicationRow | None,
        accepted: AcceptedSingleRow | None,
        task_type: str = "classification",
    ) -> tuple[FinalRow | None, str | None]:
        detection = task_type == "detection"
        # A task sent back for rework has no final until every
        # sent-back assignment returns; counting its old final
        # would report a result nobody stands behind right now.
        if any(a["status"] == "rework" for a in open_assignments):
            return None, "rework open"
        if adjudication:
            return {
                "label": adjudication["final_label"],
                "annotations": adjudication["final_annotations"],
                "provenance": "adjudicated",
                "reason": adjudication["reason"],
                "by": adjudication["adjudicator"],
            }, None
        pending = [a for a in open_assignments if a["status"] == "pending"]
        rework = [a for a in open_assignments if a["status"] == "rework"]
        if pending:
            return None, "awaiting boxes" if detection else "awaiting labels"
        if len(submissions) >= 2:
            if self._answers_equal(submissions):
                return {
                    "label": submissions[0]["label"],
                    "annotations": submissions[0]["annotations"],
                    "provenance": "agreed",
                    "reason": None,
                    "by": ", ".join(s["labeler_name"] for s in submissions),
                }, None
            if rework:
                return None, "rework open"
            return None, "disagreement not adjudicated"
        if len(submissions) == 1:
            if accepted:
                return {
                    "label": submissions[0]["label"],
                    "annotations": submissions[0]["annotations"],
                    "provenance": "single-labeled",
                    "reason": accepted["reason"],
                    "by": accepted["accepted_by"],
                }, None
            if rework:
                return None, "rework open"
            return None, (
                "single box set not accepted"
                if detection
                else "single label not accepted"
            )
        return None, "no boxes yet" if detection else "no labels yet"
