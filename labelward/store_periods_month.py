"""Monthly period report: training-session corrections, rework
counts, and the month totals.

The median finals per batch beside the totals is the middle
batch final count in the chosen period (the mean of the two
middle counts for an even batch count), each batch weighted
equally including one holding no finals, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. A period with no batch has an undefined
median, never 0, and no typical batch size is invented. The
median unlabeled per batch beside it is the same middle count
over each batch's unlabeled tasks (neither excluded nor final
without open rework, the row's own unlabeled count), each batch
weighted equally including one holding none; undefined with no
batch in the period, and no typical unlabeled count is set.
The median submitted per labeler beside the labeler rows is the
middle submitted count among the period's labeler rows (the
mean of the two middle counts for an even labeler count), each
labeler weighted equally including one who submitted none,
after the same section; a period with no labeler row has an
undefined median, never 0, and no typical submitted count is
invented.
"""

import datetime
from collections import Counter
from collections.abc import Sequence
from typing import Literal

from .store_admin_types import FinalCorrectionRow
from .store_common import (
    StoreError,
    check_no_control_chars,
    recorded_date,
)
from .store_contract import StoreContract
from .store_periods_month_people import (
    PersonAcc,
    month_people,
    person_acc,
    split_batch_rows,
    split_totals,
    totals_then_delta,
)
from .store_periods_month_training import StorePeriodsMonthTrainingMixin
from .store_periods_month_types import (
    MonthBatchRow,
    MonthCorrectionRow,
    MonthRow,
    MonthTotalsRow,
    ReworkCounts,
    ReworkEventRow,
    agreement_summary,
    correction_delta,
    rework_event_row,
    training_session_summary,
)
from .store_quality_agreement import ItemStateRow


def _median_count(counts: Sequence[int]) -> float | None:
    """Middle count, or mean of the two middle counts for an
    even number of counts (NIST/SEMATECH e-Handbook 1.3.5.1);
    no counts means undefined, never 0."""
    ordered = sorted(counts)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


class StorePeriodsMonthMixin(StorePeriodsMonthTrainingMixin, StoreContract):
    # ---------------------------------------------------------------- month

    def _rework_events(self) -> list[ReworkEventRow]:
        return [
            rework_event_row(row)
            for row in self.db.execute(
                "SELECT r.*, a.batch_id, a.labeler_id, i.external_id, "
                "l.name AS labeler_name FROM rework_requests r "
                "JOIN assignments a ON a.id = r.assignment_id "
                "JOIN items i ON i.id = a.item_id "
                "JOIN labelers l ON l.id = a.labeler_id ORDER BY r.id"
            )
        ]

    @staticmethod
    def _rework_counts(
        events: Sequence[ReworkEventRow], start: str, end: str
    ) -> ReworkCounts:
        return {
            "rework_sent_back": sum(
                1 for e in events if start <= e["sent_date"] <= end
            ),
            "rework_reworked": sum(
                1
                for e in events
                if e["outcome"] == "reworked"
                and e["resolved_date"]
                and start <= e["resolved_date"] <= end
            ),
            "rework_recalled": sum(
                1
                for e in events
                if e["outcome"] == "recalled"
                and e["resolved_date"]
                and start <= e["resolved_date"] <= end
            ),
            # Stock at period end, carried across months; never a sum.
            "rework_still_open": sum(
                1
                for e in events
                if e["sent_date"] <= end
                and not (e["resolved_date"] and e["resolved_date"] <= end)
            ),
        }

    def month(self, start: str | None, end: str | None) -> MonthRow:
        """Aggregate every batch created in a lead-chosen period.

        Owner: the QA lead chooses the period; a batch belongs to it
        by creation date, and that rule is printed on the report.
        Totals are the plain sum of the batch rows, so the monthly
        report reconciles with the batches by construction and the
        tests check it against independently computed numbers. Pooled label
        agreement is computed only over classification batches that
        share one label set; detection batches and differing label
        sets are counted and named, never silently pooled.
        """
        # Read the bounds as typed: strip() alone would silently
        # drop a whitespace control character around the date and
        # report a period the lead did not write.
        check_no_control_chars(start or "", "month period start date")
        check_no_control_chars(end or "", "month period end date")
        start_text = (start or "").strip(" \t")
        end_text = (end or "").strip(" \t")
        if not start_text or not end_text:
            raise StoreError(
                "choose the month period (start and end dates); no period is assumed"
            )
        # Strict YYYY-MM-DD, the same reading as every lead-entered
        # date: the basic (20440719) and week-date (2044-W29-4) ISO
        # forms are refused by name here, because period bounds are
        # compared as strings against recorded dates and a silently
        # accepted other form would empty the report with no refusal.
        start_checked = recorded_date(start_text, "month period start date")
        end_checked = recorded_date(end_text, "month period end date")
        if start_checked is None or end_checked is None:
            raise StoreError(
                "choose the month period (start and end dates); no period is assumed"
            )
        start_date = datetime.date.fromisoformat(start_checked)
        end_date = datetime.date.fromisoformat(end_checked)
        if end_date < start_date:
            raise StoreError(
                f"month period ends {end_checked} before it starts {start_checked}"
            )
        labelers = {entry["id"]: entry for entry in self.list_labelers()}
        labeler_names = {i: entry["name"] for i, entry in labelers.items()}
        rework_events = self._rework_events()
        batches: list[MonthBatchRow] = []
        corrections: list[MonthCorrectionRow] = []
        pooled_states: list[ItemStateRow] = []
        pooled_label_sets: set[tuple[str, ...]] = set()
        detection_batches = 0
        people: dict[int, PersonAcc] = {}
        totals_imported = 0
        totals_delivered = 0
        totals_ready = 0
        totals_excluded = 0
        totals_unlabeled = 0
        totals_final_total = 0
        totals_final_counts: Counter[str] = Counter()
        totals_per_label_final: Counter[str] = Counter()
        totals_delivery_versions = 0
        for batch in self.list_batches():
            created = batch["recorded_date"] or (batch["created_at"] or "")[:10]
            if not (start_checked <= created <= end_checked):
                continue
            quality = self.quality(batch["id"])
            deliveries = self.list_deliveries(batch["id"])
            # Delivered means inside the current delivery version,
            # read from its frozen signature; a final nobody has
            # delivered yet is ready, its own line in the sum.
            current_version = next(
                (v for v in quality["delivery_versions"] if v["status"] == "current"),
                None,
            )
            signature = (
                current_version["snapshot"].get("signature")
                if current_version
                else None
            )
            delivered_ids: set[str] | None = None
            if isinstance(signature, list):
                delivered_ids = {
                    str(entry["external_id"])
                    for entry in signature
                    if isinstance(entry, dict)
                    and entry.get("provenance") is not None
                    and not entry.get("excluded")
                }
            delivered = ready = excluded = unlabeled = 0
            for state in quality["states"]:
                if state["exclusion"]:
                    excluded += 1
                elif (
                    delivered_ids is not None
                    and state["item"]["external_id"] in delivered_ids
                ):
                    delivered += 1
                elif state["final"] is not None:
                    ready += 1
                else:
                    unlabeled += 1
            if delivered_ids is None and current_version is not None:
                # A version recorded before signatures existed: its
                # files carry the delivered count, so ready is the
                # finals beyond that count and the sum still holds.
                recorded = max(
                    (
                        d["delivered_count"]
                        for d in deliveries
                        if d["version_id"] == current_version["id"]
                    ),
                    default=0,
                )
                delivered = min(recorded, quality["items_total"] - excluded)
                ready = max(ready - delivered, 0)
                unlabeled = quality["items_total"] - excluded - delivered - ready
            # The month count is delivery versions, not files: one
            # version can hold several files (CSV + quality report),
            # and issued period snapshots already name it versions.
            # Every screen/print/CSV label must say versions.
            delivery_versions = len(
                {d["version_id"] or d["version_no"] or d["id"] for d in deliveries}
            )
            batch_rework = self._rework_counts(
                [e for e in rework_events if e["batch_id"] == batch["id"]],
                start_checked,
                end_checked,
            )
            batch_corrections = self.list_final_corrections(batch["id"])
            corrections.extend(
                {**c, "batch_name": batch["name"]} for c in batch_corrections
            )
            active = [c for c in batch_corrections if c["status"] != "withdrawn"]

            def _then(
                now_counts: dict[str, int] | None,
                key: Literal["per_label_final", "final_counts"],
                active: list[FinalCorrectionRow] = active,
            ) -> dict[str, int] | None:
                if now_counts is None:
                    return None
                then = dict(now_counts)
                for c in active:
                    for name, delta in correction_delta(c["diff"], "batch_delta")[
                        key
                    ].items():
                        then[name] = then.get(name, 0) - delta
                return then

            row: MonthBatchRow = {
                "batch_id": batch["id"],
                "name": batch["name"],
                "task_type": batch["task_type"],
                "label_set": batch["label_set"],
                "created_at": batch["created_at"],
                "imported": quality["items_total"],
                "delivered": delivered,
                "ready": ready,
                "excluded": excluded,
                "unlabeled": unlabeled,
                "final_total": quality["final_total"],
                "final_counts": quality["final_counts"],
                "per_label_final": quality["per_label_final"],
                "delivery_versions": delivery_versions,
                "rework_sent_back": batch_rework["rework_sent_back"],
                "rework_reworked": batch_rework["rework_reworked"],
                "rework_recalled": batch_rework["rework_recalled"],
                "rework_still_open": batch_rework["rework_still_open"],
                "corrections": batch_corrections,
                "per_label_final_then": _then(
                    quality["per_label_final"], "per_label_final"
                ),
                "final_counts_then": _then(quality["final_counts"], "final_counts"),
                "project_id": batch["project_id"],
                "project_name": batch["project_name"],
                "detection_delivered": (
                    delivered if batch["task_type"] == "detection" else 0
                ),
                "classification_finals": (
                    0 if batch["task_type"] == "detection" else quality["final_total"]
                ),
                "compared_original": (
                    0
                    if batch["task_type"] == "detection"
                    else quality["original"]["raw_compared"]
                ),
                "agreed_original": (
                    0
                    if batch["task_type"] == "detection"
                    else quality["original"]["raw_agreed"]
                ),
                "agreement_original": agreement_summary(quality["original"]),
                "agreement_current": agreement_summary(quality),
                "instructions": quality["instructions"],
            }
            batches.append(row)
            totals_imported += row["imported"]
            totals_delivered += row["delivered"]
            totals_ready += row["ready"]
            totals_excluded += row["excluded"]
            totals_unlabeled += row["unlabeled"]
            totals_final_total += row["final_total"]
            totals_delivery_versions += row["delivery_versions"]
            totals_final_counts.update(quality["final_counts"])
            if quality["per_label_final"]:
                totals_per_label_final.update(quality["per_label_final"])
            if batch["task_type"] == "detection":
                detection_batches += 1
            else:
                pooled_states.extend(quality["states"])
                pooled_label_sets.add(tuple(batch["label_set"]))
            for profiles, original in (
                (quality["per_labeler"], False),
                (quality["per_labeler_original"], True),
            ):
                for profile in profiles:
                    person = people.setdefault(
                        profile["labeler_id"],
                        person_acc(profile["labeler_id"], profile["name"]),
                    )
                    if not original:
                        person["batches"].add(batch["id"])
                        person["assignments"] += profile["assigned"]
                        person["submitted"] += profile["submitted"]
                        person["pending"] += profile["pending"]
                        person["rework_open_assignments"] += profile["rework"]
                        person["cancelled"] += profile["cancelled"]
                        person["matched_final"] += profile["matched_final"]
                        person["compared_final"] += profile["compared_with_final"]
                    else:
                        person["matched_final_original"] += profile["matched_final"]
                        person["compared_final_original"] += profile[
                            "compared_with_final"
                        ]
        # Totals are the sum of the printed batch rows, so send-back
        # totals and per-labeler send-backs count only events from
        # batches created in this period; an older batch's December
        # send-back belongs to that batch's own period rows, never
        # to a month whose printed rows do not include it.
        period_batch_ids = {b["batch_id"] for b in batches}
        period_rework = [e for e in rework_events if e["batch_id"] in period_batch_ids]
        totals_rework = self._rework_counts(period_rework, start_checked, end_checked)
        for labeler_id in {e["labeler_id"] for e in period_rework}:
            person = people.setdefault(
                labeler_id,
                person_acc(labeler_id, labeler_names.get(labeler_id, str(labeler_id))),
            )
            counts = self._rework_counts(
                [e for e in period_rework if e["labeler_id"] == labeler_id],
                start_checked,
                end_checked,
            )
            person["rework_sent_back"] = counts["rework_sent_back"]
            person["rework_reworked"] = counts["rework_reworked"]
            person["rework_recalled"] = counts["rework_recalled"]
            person["rework_still_open"] = counts["rework_still_open"]
        totals: MonthTotalsRow = {
            "imported": totals_imported,
            "delivered": totals_delivered,
            "ready": totals_ready,
            "excluded": totals_excluded,
            "unlabeled": totals_unlabeled,
            "final_total": totals_final_total,
            "final_counts": dict(totals_final_counts),
            "per_label_final": dict(totals_per_label_final),
            "delivery_versions": totals_delivery_versions,
            "rework_sent_back": totals_rework["rework_sent_back"],
            "rework_reworked": totals_rework["rework_reworked"],
            "rework_recalled": totals_rework["rework_recalled"],
            "rework_still_open": totals_rework["rework_still_open"],
        }
        active_corrections = [c for c in corrections if c["status"] != "withdrawn"]
        totals_then, totals_delta = totals_then_delta(totals, active_corrections)
        pooled_note = None
        if detection_batches:
            pooled_note = (
                f"{detection_batches} detection batch(es) are not in "
                "the pooled label agreement; no box-match rule is claimed"
            )
        if len(pooled_label_sets) > 1:
            pooled = pooled_original = None
            pooled_note = (
                "classification batches in this period do not share "
                "one label set, so label agreement is not pooled; "
                "per-batch numbers above stand"
            )
        else:
            pooled = agreement_summary(
                self._agreement(
                    pooled_states,
                    "active_submissions",
                    "label",
                    "classification",
                    labeler_names,
                    len(next(iter(pooled_label_sets))) if pooled_label_sets else 0,
                )
            )
            pooled_original = agreement_summary(
                self._agreement(
                    pooled_states,
                    "all_submissions",
                    "original_label",
                    "classification",
                    labeler_names,
                    len(next(iter(pooled_label_sets))) if pooled_label_sets else 0,
                )
            )
        median_batch_finals = _median_count([b["final_total"] for b in batches])
        median_batch_unlabeled = _median_count([b["unlabeled"] for b in batches])
        per_labeler = month_people(people, labelers, active_corrections)
        median_submitted_per_labeler = _median_count(
            [person["submitted"] for person in per_labeler]
        )
        project_split = self._project_split(split_batch_rows(batches))
        self._check_project_split(project_split, split_totals(totals))
        return {
            "project_split": project_split,
            "period": {"start": start_checked, "end": end_checked},
            "batches": batches,
            "median_batch_finals": median_batch_finals,
            "median_batch_unlabeled": median_batch_unlabeled,
            "median_submitted_per_labeler": median_submitted_per_labeler,
            "corrections": corrections,
            "totals": totals,
            "totals_then": totals_then,
            "totals_delta": totals_delta,
            "pooled": pooled,
            "pooled_original": pooled_original,
            "pooled_note": pooled_note,
            "detection_batches": detection_batches,
            "per_labeler": per_labeler,
            "error_patterns": self.error_patterns(
                batch_ids=[b["batch_id"] for b in batches]
            ),
            "training_sessions": [
                training_session_summary(s)
                for s in self.list_training_sessions()
                if start_checked
                <= (s["recorded_date"] or (s["created_at"] or "")[:10])
                <= end_checked
            ],
        }
