"""Row shapes for store_quality.

The TypedDicts name every field the quality report carries, checked
against store_core_schema; the per-task state and agreement shapes
live in store_quality_agreement. Behavior unchanged.
"""

import json
import sqlite3
from typing import TypedDict

from .store_admin_types import FinalCorrectionRow
from .store_batches_types import BatchRow
from .store_delivery_types import DeliveryVersionRow
from .store_instructions_types import BatchInstructionsRow
from .store_quality_agreement import (
    AdjudicationRow,
    AgreementRow,
    AssignmentRow,
    CancelledRow,
    HistoryRow,
    ItemStateRow,
    LabelerProfileRow,
)
from .store_work_submit import StoredAnnotation


class ReworkRow(TypedDict):
    """One rework request in the quality report, with its outcome."""

    id: int
    assignment_id: int
    reason: str
    requested_by: str
    created_at: str
    resolved_at: str | None
    recalled_at: str | None
    recorded_date: str | None
    resolved_recorded_date: str | None
    recalled_recorded_date: str | None
    item_id: int
    labeler_id: int
    external_id: str
    labeler_name: str
    rework_answer_label: str | None
    rework_answer_annotations: list[StoredAnnotation] | None
    outcome: str


class SingleLabeledTaskRow(TypedDict):
    """One task whose final is an accepted single label."""

    external_id: str
    item_id: int
    final_label: str | None
    final_annotations: list[StoredAnnotation]
    labeler_name: str | None
    accepted_by: str | None
    reason: str | None
    accepted_at: str | None


class AdjudicationEntryRow(AdjudicationRow):
    """One adjudication in the report, named by its task."""

    external_id: str


class QualityReportRow(AgreementRow):
    """The quality report (store.quality): the current agreement
    spread in, plus originals, profiles, finals and rework."""

    batch: BatchRow
    instructions: BatchInstructionsRow | None
    items_total: int
    states: list[ItemStateRow]
    original: AgreementRow
    per_labeler: list[LabelerProfileRow]
    per_labeler_original: list[LabelerProfileRow]
    final_counts: dict[str, int]
    final_total: int
    no_final_counts: dict[str, int]
    per_label_final: dict[str, int] | None
    final_box_counts_by_label: dict[str, int] | None
    final_box_provenance: dict[str, int] | None
    final_box_sets_decided: int | None
    rework: list[ReworkRow]
    open_rework: list[ReworkRow]
    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int
    single_labeled_tasks: list[SingleLabeledTaskRow]
    adjudications: list[AdjudicationEntryRow]
    corrections: list[FinalCorrectionRow]
    delivery_versions: list[DeliveryVersionRow]
    current_delivery_version: int | None


def opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def annotations(text: str) -> list[StoredAnnotation]:
    """Stored annotations as written; shape checked by writers."""
    loaded: list[StoredAnnotation] = json.loads(text)
    return loaded


def assignment_row(row: sqlite3.Row) -> AssignmentRow:
    return {
        "id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "item_id": int(row["item_id"]),
        "labeler_id": int(row["labeler_id"]),
        "kind": str(row["kind"]),
        "status": str(row["status"]),
        "instruction_version_id": opt_int(row["instruction_version_id"]),
        "created_at": str(row["created_at"]),
        "labeler_name": str(row["labeler_name"]),
        "submission": None,
        "open_rework": None,
    }


def history_row(row: sqlite3.Row) -> HistoryRow:
    return {
        "id": int(row["id"]),
        "submission_id": int(row["submission_id"]),
        "label": opt_str(row["label"]),
        "submitted_at": str(row["submitted_at"]),
        "archived_at": str(row["archived_at"]),
        "note": opt_str(row["note"]),
        "annotations": annotations(str(row["annotations_json"])),
    }


def adjudication_row(row: sqlite3.Row) -> AdjudicationRow:
    return {
        "id": int(row["id"]),
        "item_id": int(row["item_id"]),
        "final_label": opt_str(row["final_label"]),
        "reason": str(row["reason"]),
        "adjudicator": str(row["adjudicator"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
        "final_annotations": annotations(str(row["final_annotations_json"])),
    }


def cancelled_row(row: sqlite3.Row) -> CancelledRow:
    return {
        "id": int(row["id"]),
        "item_id": int(row["item_id"]),
        "labeler_id": int(row["labeler_id"]),
        "created_at": str(row["created_at"]),
        "labeler_name": str(row["labeler_name"]),
    }


def rework_row(row: sqlite3.Row) -> ReworkRow:
    current_label = opt_str(row["current_label"])
    current_annotations = opt_str(row["current_annotations_json"])
    answer_annotations = opt_str(row["answer_annotations_json"])
    rework_answer_label = opt_str(row["answer_label"])
    rework_answer_annotations = (
        annotations(answer_annotations) if answer_annotations else None
    )
    if row["recalled_at"]:
        outcome = "recalled"
        rework_answer_label = None
        rework_answer_annotations = None
    elif row["resolved_at"]:
        outcome = "reworked"
        if rework_answer_annotations is None:
            # Send-back resolved before the answer was recorded on
            # the request: the current answer is the best record
            # left, and it is stated as the rework answer.
            rework_answer_label = current_label
            rework_answer_annotations = (
                annotations(current_annotations) if current_annotations else None
            )
    else:
        outcome = "open"
        rework_answer_label = None
        rework_answer_annotations = None
    return {
        "id": int(row["id"]),
        "assignment_id": int(row["assignment_id"]),
        "reason": str(row["reason"]),
        "requested_by": str(row["requested_by"]),
        "created_at": str(row["created_at"]),
        "resolved_at": opt_str(row["resolved_at"]),
        "recalled_at": opt_str(row["recalled_at"]),
        "recorded_date": opt_str(row["recorded_date"]),
        "resolved_recorded_date": opt_str(row["resolved_recorded_date"]),
        "recalled_recorded_date": opt_str(row["recalled_recorded_date"]),
        "item_id": int(row["item_id"]),
        "labeler_id": int(row["labeler_id"]),
        "external_id": str(row["external_id"]),
        "labeler_name": str(row["labeler_name"]),
        "rework_answer_label": rework_answer_label,
        "rework_answer_annotations": rework_answer_annotations,
        "outcome": outcome,
    }
