"""Month per-labeler accumulation and correction then/delta.

Split from store_periods_month so that module stays under the size
cap; the counts are the plain sums the month report reconciles
against, and the then figures are the totals before the active
corrections, by their stored month_delta. Behavior unchanged.
"""

from collections.abc import Mapping, Sequence

from .store_batches_labelers import LabelerRow
from .store_common import joined_text
from .store_periods_month_types import (
    LabelCountsRow,
    MonthBatchRow,
    MonthCorrectionRow,
    MonthPersonRow,
    MonthTotalsRow,
    PersonCountsBase,
    correction_delta,
)
from .store_periods_split import PeriodTotalsRow, SplitBatchRow


class PersonAcc(PersonCountsBase):
    """One labeler's month counts while batches are summed; the
    batch set becomes its count in the finished person row."""

    labeler_id: int
    name: str
    batches: set[int]


def person_acc(labeler_id: int, name: str) -> PersonAcc:
    return {
        "labeler_id": labeler_id,
        "name": name,
        "batches": set(),
        "assignments": 0,
        "submitted": 0,
        "pending": 0,
        "rework_open_assignments": 0,
        "cancelled": 0,
        "matched_final": 0,
        "compared_final": 0,
        "matched_final_original": 0,
        "compared_final_original": 0,
        "rework_sent_back": 0,
        "rework_reworked": 0,
        "rework_recalled": 0,
        "rework_still_open": 0,
    }


def month_people(
    people: Mapping[int, PersonAcc],
    labelers: Mapping[int, LabelerRow],
    active_corrections: Sequence[MonthCorrectionRow],
) -> list[MonthPersonRow]:
    """Finished person rows: roster standing beside the counts, and
    the matched/compared figures before the active corrections."""
    per_labeler: list[MonthPersonRow] = []
    for acc in people.values():
        record = labelers.get(acc["labeler_id"])
        matched_delta = compared_delta = 0
        for c in active_corrections:
            profile_delta = correction_delta(c["diff"], "month_delta")["profiles"].get(
                acc["name"], {}
            )
            matched_delta += profile_delta.get("matched_final", 0)
            compared_delta += profile_delta.get("compared_final", 0)
        per_labeler.append(
            {
                "labeler_id": acc["labeler_id"],
                "name": acc["name"],
                "batches": len(acc["batches"]),
                "assignments": acc["assignments"],
                "submitted": acc["submitted"],
                "pending": acc["pending"],
                "rework_open_assignments": acc["rework_open_assignments"],
                "cancelled": acc["cancelled"],
                "matched_final": acc["matched_final"],
                "compared_final": acc["compared_final"],
                "matched_final_original": acc["matched_final_original"],
                "compared_final_original": acc["compared_final_original"],
                "rework_sent_back": acc["rework_sent_back"],
                "rework_reworked": acc["rework_reworked"],
                "rework_recalled": acc["rework_recalled"],
                "rework_still_open": acc["rework_still_open"],
                "status": record["status"] if record else "active",
                "joined_at": (joined_text(record["joined_date"]) if record else None),
                "left_at": (
                    (record["left_date"] or record["left_at"]) if record else None
                ),
                "left_reason": record["left_reason"] if record else None,
                "matched_final_then": acc["matched_final"] - matched_delta,
                "compared_final_then": acc["compared_final"] - compared_delta,
                "matched_final_delta": matched_delta,
            }
        )
    per_labeler.sort(key=lambda p: p["name"])
    return per_labeler


def totals_then_delta(
    totals: MonthTotalsRow,
    active_corrections: Sequence[MonthCorrectionRow],
) -> tuple[LabelCountsRow, LabelCountsRow]:
    """(then, delta) label counts: the totals before the active
    corrections, and the corrections' summed month_delta."""
    totals_delta: LabelCountsRow = {"per_label_final": {}, "final_counts": {}}
    for c in active_corrections:
        delta = correction_delta(c["diff"], "month_delta")
        for name, amount in delta["per_label_final"].items():
            totals_delta["per_label_final"][name] = (
                totals_delta["per_label_final"].get(name, 0) + amount
            )
        for name, amount in delta["final_counts"].items():
            totals_delta["final_counts"][name] = (
                totals_delta["final_counts"].get(name, 0) + amount
            )
    totals_then: LabelCountsRow = {"per_label_final": {}, "final_counts": {}}
    for key in ("per_label_final", "final_counts"):
        then = dict(totals[key])
        for name, amount in totals_delta[key].items():
            then[name] = then.get(name, 0) - amount
        totals_then[key] = then
        for name in totals[key]:
            totals_delta[key].setdefault(name, 0)
    return totals_then, totals_delta


def split_batch_rows(batches: Sequence[MonthBatchRow]) -> list[SplitBatchRow]:
    """The per-batch fields the project split sums, projected from
    the month batch rows."""
    return [
        {
            "project_name": b["project_name"],
            "project_id": b["project_id"],
            "imported": b["imported"],
            "delivered": b["delivered"],
            "ready": b["ready"],
            "excluded": b["excluded"],
            "unlabeled": b["unlabeled"],
            "detection_delivered": b["detection_delivered"],
            "classification_finals": b["classification_finals"],
            "compared_original": b["compared_original"],
            "agreed_original": b["agreed_original"],
            "final_counts": b["final_counts"],
            "per_label_final": b["per_label_final"],
        }
        for b in batches
    ]


def split_totals(totals: MonthTotalsRow) -> PeriodTotalsRow:
    """The period totals the project split is reconciled against."""
    return {
        "imported": totals["imported"],
        "delivered": totals["delivered"],
        "ready": totals["ready"],
        "excluded": totals["excluded"],
        "unlabeled": totals["unlabeled"],
    }
