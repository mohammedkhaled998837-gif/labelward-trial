"""Row shapes for store_admin.

The TypedDicts name every stored column the admin methods return,
checked against store_core_schema (final_corrections.recorded_date
is added by the store.py migration); the per-task state shape is
the quality report's, except that item_state on a missing task
still answers with item None, as it always has. Behavior unchanged.
"""

import sqlite3
from typing import TypedDict

from .store_batches_types import ItemRow
from .store_common import (
    BatchDecisionRow,
)
from .store_quality_agreement import (
    AcceptedSingleRow,
    AdjudicationRow,
    FinalRow,
    ItemStateBase,
)
from .store_work_submit import StoredAnnotation


class EventRow(TypedDict):
    """One events table row, as list_events returns it."""

    id: int
    batch_id: int | None
    item_id: int | None
    kind: str
    actor: str | None
    detail: str | None
    created_at: str


class AllEventRow4064(TypedDict):
    """One events row with its batch name and task id as recorded
    now, as the all-batch event log register reads it."""

    batch_name: str | None
    task_id: str | None
    kind: str
    detail: str
    actor: str
    created_at: str


WithdrawnLabelDecisionRow4014 = BatchDecisionRow


ReworkNoteDecisionRow4038 = BatchDecisionRow


class PreviousSnapshotRow(TypedDict, total=False):
    """The final/adjudication/accepted-single snapshot a correction
    froze, as final_snapshot recorded it (empty on old records)."""

    final: FinalRow | None
    adjudication: AdjudicationRow | None
    accepted_single: AcceptedSingleRow | None


class FinalCorrectionRow(TypedDict):
    """One final_corrections row, as get_final_correction returns
    it: the *_json columns read back without the suffix."""

    id: int
    batch_id: int
    item_id: int
    external_id: str
    previous_provenance: str | None
    previous_label: str | None
    previous_reason: str | None
    previous_by: str | None
    previous_version_no: int
    new_label: str | None
    new_fact: str
    reason: str
    corrected_by: str
    created_at: str
    recorded_date: str | None
    version_no: int
    status: str
    withdrawn_by: str | None
    withdrawn_at: str | None
    withdraw_reason: str | None
    previous_annotations: list[StoredAnnotation]
    new_annotations: list[StoredAnnotation]
    previous_snapshot: PreviousSnapshotRow
    diff: dict[str, object]
    affected: dict[str, object]


class AllFinalCorrectionRow(FinalCorrectionRow):
    """One final correction with its batch name as recorded now,
    for the all-batch register."""

    batch_name: str


class AdminItemStateRow(ItemStateBase):
    """One task's state (store.item_state row); item is None when
    the task does not exist, and the rest is then empty."""

    item: ItemRow | None


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def event_row(row: sqlite3.Row) -> EventRow:
    return {
        "id": int(row["id"]),
        "batch_id": _opt_int(row["batch_id"]),
        "item_id": _opt_int(row["item_id"]),
        "kind": str(row["kind"]),
        "actor": _opt_str(row["actor"]),
        "detail": _opt_str(row["detail"]),
        "created_at": str(row["created_at"]),
    }
