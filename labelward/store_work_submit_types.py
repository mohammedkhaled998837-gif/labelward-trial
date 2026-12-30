"""Row shapes and row readers for assignments and submissions."""

import json
import sqlite3
from typing import TYPE_CHECKING, TypedDict

from .store_common import (
    Annotation,
    StoreError,
)

if TYPE_CHECKING:
    pass


class StoredAnnotation(Annotation, total=False):
    """One stored answer: a label, its box set if any, and the source
    record's extra fields kept from import (export reads them back)."""

    extra: dict[str, object]


class HistoryRow(TypedDict):
    """One archived previous answer (submission_history)."""

    id: int
    submission_id: int
    label: str | None
    submitted_at: str
    archived_at: str
    note: str | None
    annotations: list[StoredAnnotation]


class _SubmissionBase(TypedDict):
    """The assignment's current answer (submissions)."""

    id: int
    assignment_id: int
    item_id: int
    labeler_id: int
    label: str | None
    status: str
    revision: int
    submitted_at: str
    annotations: list[StoredAnnotation]


class SubmissionRow(_SubmissionBase, total=False):
    """A submission with its archived history and original answer,
    as get_assignment attaches them."""

    history: list[HistoryRow]
    original_label: str | None
    original_annotations: list[StoredAnnotation]


class PreviousAnswerRow(TypedDict):
    """One replaced previous answer in a batch (submission_history
    joined to its task and labeler), newest first."""

    id: int
    external_id: str
    labeler_name: str
    label: str | None
    annotations: list[StoredAnnotation]
    submitted_at: str
    archived_at: str
    note: str | None


class OpenReworkRow(TypedDict):
    """One open send-back request (rework_requests)."""

    id: int
    assignment_id: int
    reason: str
    requested_by: str
    created_at: str
    resolved_at: str | None
    answer_label: str | None
    answer_annotations_json: str | None
    recalled_at: str | None
    recorded_date: str | None
    resolved_recorded_date: str | None
    recalled_recorded_date: str | None


class _AssignmentBase(TypedDict):
    """The assignment fields every assignment row carries."""

    id: int
    batch_id: int
    item_id: int
    labeler_id: int
    kind: str
    status: str
    instruction_version_id: int | None
    created_at: str


class AssignmentRow(_AssignmentBase):
    """One assignment joined with its task, batch, and labeler,
    as get_assignment returns it."""

    external_id: str
    text: str | None
    image: str | None
    width: float | None
    height: float | None
    batch_name: str
    task_type: str
    box_coord: str | None
    labeler_name: str
    metadata: dict[str, object]
    label_set: list[str]
    submission: SubmissionRow | None
    open_rework: OpenReworkRow | None


class _BatchRow(TypedDict):
    """The batch fields submission validation reads (get_batch)."""

    task_type: str
    label_set: list[str]
    box_coord: str | None


class _ItemRow(TypedDict):
    """The item fields submission validation reads (get_item)."""

    id: int
    batch_id: int
    external_id: str
    width: float | None
    height: float | None


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _opt_float(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _metadata(text: str) -> dict[str, object]:
    loaded: object = json.loads(text)
    if not isinstance(loaded, dict):
        raise StoreError(
            "the stored task metadata is not a set of named fields; nothing was changed"
        )
    return {str(key): value for key, value in loaded.items()}


def _label_set(text: str) -> list[str]:
    loaded: object = json.loads(text)
    if not isinstance(loaded, list) or not all(
        isinstance(label, str) for label in loaded
    ):
        raise StoreError(
            "the stored batch label set is not a list of labels; nothing was changed"
        )
    return [str(label) for label in loaded]


def _annotations(text: str) -> list[StoredAnnotation]:
    loaded: object = json.loads(text)
    if not isinstance(loaded, list):
        raise StoreError(
            "the stored answer is not a list of annotations; nothing was changed"
        )
    annotations: list[StoredAnnotation] = []
    for entry in loaded:
        if not isinstance(entry, dict) or not isinstance(entry.get("label"), str):
            raise StoreError("a stored annotation has no label; nothing was changed")
        annotation: StoredAnnotation = {"label": str(entry["label"])}
        if "bbox" in entry:
            bbox = entry["bbox"]
            if bbox is None:
                annotation["bbox"] = None
            elif isinstance(bbox, list) and all(
                isinstance(value, (int, float)) and not isinstance(value, bool)
                for value in bbox
            ):
                annotation["bbox"] = [float(value) for value in bbox]
            else:
                raise StoreError(
                    "a stored annotation box is not a list of numbers; "
                    "nothing was changed"
                )
        if "coord" in entry:
            annotation["coord"] = _opt_str(entry["coord"])
        if "extra" in entry:
            extra = entry["extra"]
            if not isinstance(extra, dict):
                raise StoreError(
                    "a stored annotation's extra fields are not named "
                    "fields; nothing was changed"
                )
            annotation["extra"] = {str(key): value for key, value in extra.items()}
        annotations.append(annotation)
    return annotations


def _submission_row(row: sqlite3.Row) -> SubmissionRow:
    return {
        "id": int(row["id"]),
        "assignment_id": int(row["assignment_id"]),
        "item_id": int(row["item_id"]),
        "labeler_id": int(row["labeler_id"]),
        "label": _opt_str(row["label"]),
        "status": str(row["status"]),
        "revision": int(row["revision"]),
        "submitted_at": str(row["submitted_at"]),
        "annotations": _annotations(str(row["annotations_json"])),
    }


def _history_row(row: sqlite3.Row) -> HistoryRow:
    return {
        "id": int(row["id"]),
        "submission_id": int(row["submission_id"]),
        "label": _opt_str(row["label"]),
        "submitted_at": str(row["submitted_at"]),
        "archived_at": str(row["archived_at"]),
        "note": _opt_str(row["note"]),
        "annotations": _annotations(str(row["annotations_json"])),
    }


def _open_rework_row(row: sqlite3.Row) -> OpenReworkRow:
    return {
        "id": int(row["id"]),
        "assignment_id": int(row["assignment_id"]),
        "reason": str(row["reason"]),
        "requested_by": str(row["requested_by"]),
        "created_at": str(row["created_at"]),
        "resolved_at": _opt_str(row["resolved_at"]),
        "answer_label": _opt_str(row["answer_label"]),
        "answer_annotations_json": _opt_str(row["answer_annotations_json"]),
        "recalled_at": _opt_str(row["recalled_at"]),
        "recorded_date": _opt_str(row["recorded_date"]),
        "resolved_recorded_date": _opt_str(row["resolved_recorded_date"]),
        "recalled_recorded_date": _opt_str(row["recalled_recorded_date"]),
    }
