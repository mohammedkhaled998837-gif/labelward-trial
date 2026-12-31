"""Row shapes for store_periods_month.

The TypedDicts name every field the month aggregate carries, checked
against the batch/quality/delivery rows it sums; the correction-diff
and agreement-summary readers narrow the stored dict shapes field by
field instead of assuming them, so a malformed stored record is
refused named instead of crashing the report. Behavior unchanged.
"""

import sqlite3
from typing import Literal, TypedDict

from .span_agreement import SpanAgreementRow
from .store_admin_types import FinalCorrectionRow
from .store_common import StoreError
from .store_instructions_types import BatchInstructionsRow
from .store_periods_split import MonthTotalsRow as MonthTotalsRow
from .store_periods_split import SplitRow
from .store_quality_agreement import AgreementRow, PairwiseRow
from .store_training import ErrorPatterns
from .store_training_types import TrainingSessionRow
from .store_training_types import (
    TrainingSessionSummaryRow as TrainingSessionSummaryRow,
)
from .store_work_submit_types import OpenReworkRow


class ReworkEventRow(OpenReworkRow):
    """One rework_requests row joined to its assignment and labeler,
    with the sent/resolved dates and outcome the month counts read."""

    batch_id: int
    external_id: str
    labeler_id: int
    labeler_name: str
    sent_date: str
    resolved_date: str | None
    outcome: str


class ReworkCounts(TypedDict):
    """The four rework counts a period row carries."""

    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int


class _AgreementSummaryBase(TypedDict):
    """Agreement numbers without the per-task state payload, as
    _agreement_summary strips them."""

    task_type: str
    double_finished: int
    raw_agreed: int
    raw_compared: int
    raw_agreement: float | None
    pairwise: list[PairwiseRow]
    alpha: float | None
    coincidence: dict[str, dict[str, float]]
    exact_box_set_compared: int
    exact_box_set_matched: int


class AgreementSummaryRow(_AgreementSummaryBase, total=False):
    # Absent in summaries stored before span agreement existed.
    span_agreement: SpanAgreementRow


class MonthCorrectionRow(FinalCorrectionRow):
    """One final correction in the month report, named by its batch."""

    batch_name: str


class MonthBatchRow(TypedDict):
    """One batch row of the month aggregate: the plain counts the
    totals sum, plus its corrections and agreement summaries."""

    batch_id: int
    name: str
    task_type: str
    label_set: list[str]
    created_at: str
    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    final_total: int
    final_counts: dict[str, int]
    per_label_final: dict[str, int] | None
    delivery_versions: int
    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int
    corrections: list[FinalCorrectionRow]
    per_label_final_then: dict[str, int] | None
    final_counts_then: dict[str, int] | None
    project_id: int | None
    project_name: str | None
    detection_delivered: int
    classification_finals: int
    compared_original: int
    agreed_original: int
    agreement_original: AgreementSummaryRow
    agreement_current: AgreementSummaryRow
    instructions: BatchInstructionsRow | None


class LabelCountsRow(TypedDict):
    """Then/delta label counts beside the month totals."""

    per_label_final: dict[str, int]
    final_counts: dict[str, int]


class PersonCountsBase(ReworkCounts):
    """The month counts one labeler row carries."""

    assignments: int
    submitted: int
    pending: int
    rework_open_assignments: int
    cancelled: int
    matched_final: int
    compared_final: int
    matched_final_original: int
    compared_final_original: int


class MonthPersonRow(PersonCountsBase):
    """One labeler row of the month aggregate, with the roster
    standing and the correction then/delta beside the counts."""

    labeler_id: int
    name: str
    batches: int
    status: str
    joined_at: str | None
    left_at: str | None
    left_reason: str | None
    matched_final_then: int
    compared_final_then: int
    matched_final_delta: int


class MonthPeriodRow(TypedDict):
    """The lead-chosen period the month aggregate covers."""

    start: str
    end: str


class MonthRow(TypedDict):
    """The store.month aggregate for one lead-chosen period."""

    project_split: list[SplitRow]
    period: MonthPeriodRow
    batches: list[MonthBatchRow]
    median_batch_finals: float | None
    median_batch_unlabeled: float | None
    median_submitted_per_labeler: float | None
    corrections: list[MonthCorrectionRow]
    totals: MonthTotalsRow
    totals_then: LabelCountsRow
    totals_delta: LabelCountsRow
    pooled: AgreementSummaryRow | None
    pooled_original: AgreementSummaryRow | None
    pooled_note: str | None
    detection_batches: int
    per_labeler: list[MonthPersonRow]
    error_patterns: ErrorPatterns
    training_sessions: list[TrainingSessionSummaryRow]


class ProfileDeltaRow(TypedDict, total=False):
    """One labeler's matched/compared delta in a correction diff;
    an older diff may name only one of the two."""

    matched_final: int
    compared_final: int


class CorrectionDeltaRow(TypedDict):
    """One batch_delta/month_delta block of a correction diff."""

    per_label_final: dict[str, int]
    final_counts: dict[str, int]
    profiles: dict[str, ProfileDeltaRow]


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def rework_event_row(row: sqlite3.Row) -> ReworkEventRow:
    recorded = _opt_str(row["recorded_date"])
    created_at = str(row["created_at"])
    resolved_at = _opt_str(row["resolved_at"])
    recalled_at = _opt_str(row["recalled_at"])
    return {
        "id": int(row["id"]),
        "assignment_id": int(row["assignment_id"]),
        "reason": str(row["reason"]),
        "requested_by": str(row["requested_by"]),
        "created_at": created_at,
        "resolved_at": resolved_at,
        "answer_label": _opt_str(row["answer_label"]),
        "answer_annotations_json": _opt_str(row["answer_annotations_json"]),
        "recalled_at": recalled_at,
        "recorded_date": recorded,
        "resolved_recorded_date": _opt_str(row["resolved_recorded_date"]),
        "recalled_recorded_date": _opt_str(row["recalled_recorded_date"]),
        "batch_id": int(row["batch_id"]),
        "external_id": str(row["external_id"]),
        "labeler_id": int(row["labeler_id"]),
        "labeler_name": str(row["labeler_name"]),
        "sent_date": recorded or created_at[:10],
        "resolved_date": (
            _opt_str(row["resolved_recorded_date"]) or (resolved_at or "")[:10] or None
        ),
        "outcome": (
            "recalled" if recalled_at else "reworked" if resolved_at else "open"
        ),
    }


def training_session_summary(
    session: TrainingSessionRow,
) -> TrainingSessionSummaryRow:
    return {
        "id": session["id"],
        "labeler_id": session["labeler_id"],
        "labeler_name": session["labeler_name"],
        "name": session["name"],
        "bar_name": session["bar_name"],
        "bar_percent": session["bar_percent"],
        "status": session["status"],
        "created_by": session["created_by"],
        "created_at": session["created_at"],
        "attended_at": session["attended_at"],
        "attended_recorded_by": session["attended_recorded_by"],
        "completed_at": session["completed_at"],
        "completed_by": session["completed_by"],
        "cancelled_at": session["cancelled_at"],
        "cancelled_by": session["cancelled_by"],
        "cancel_reason": session["cancel_reason"],
        "recorded_date": session["recorded_date"],
        "total": session["total"],
        "before_compared": session["before_compared"],
        "before_matched": session["before_matched"],
        "after_answered": session["after_answered"],
        "after_matched": session["after_matched"],
        "before_percent": session["before_percent"],
        "after_percent": session["after_percent"],
        "bar_met": session["bar_met"],
    }


def _refuse(what: str) -> StoreError:
    return StoreError(
        f"the stored {what} is not the shape this program writes, "
        "so the month report is not served; nothing was changed"
    )


def _int(value: object, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _refuse(what)
    return value


def _counts(value: object, what: str) -> dict[str, int]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise _refuse(what)
    return {str(key): _int(entry, what) for key, entry in value.items()}


def agreement_summary(agreement: AgreementRow) -> AgreementSummaryRow:
    """The agreement numbers without the per-task state payload,
    the same fields _agreement_summary strips to."""
    return {
        "task_type": agreement["task_type"],
        "double_finished": agreement["double_finished"],
        "raw_agreed": agreement["raw_agreed"],
        "raw_compared": agreement["raw_compared"],
        "raw_agreement": agreement["raw_agreement"],
        "pairwise": agreement["pairwise"],
        "alpha": agreement["alpha"],
        "coincidence": agreement["coincidence"],
        "exact_box_set_compared": agreement["exact_box_set_compared"],
        "exact_box_set_matched": agreement["exact_box_set_matched"],
        "span_agreement": agreement["span_agreement"],
    }


def correction_delta(
    diff: dict[str, object], key: Literal["batch_delta", "month_delta"]
) -> CorrectionDeltaRow:
    """One delta block of a stored correction diff; a missing block
    reads as no delta, as the month sums already treated it."""
    block = diff.get(key)
    if block is None:
        return {"per_label_final": {}, "final_counts": {}, "profiles": {}}
    if not isinstance(block, dict):
        raise _refuse("correction diff")
    profiles = block.get("profiles")
    if profiles is None:
        profiles = {}
    if not isinstance(profiles, dict):
        raise _refuse("correction diff")
    narrowed: dict[str, ProfileDeltaRow] = {}
    for name, delta in profiles.items():
        if not isinstance(delta, dict):
            raise _refuse("correction diff")
        entry: ProfileDeltaRow = {}
        if "matched_final" in delta:
            entry["matched_final"] = _int(delta["matched_final"], "correction diff")
        if "compared_final" in delta:
            entry["compared_final"] = _int(delta["compared_final"], "correction diff")
        narrowed[str(name)] = entry
    return {
        "per_label_final": _counts(block.get("per_label_final"), "correction diff"),
        "final_counts": _counts(block.get("final_counts"), "correction diff"),
        "profiles": narrowed,
    }
