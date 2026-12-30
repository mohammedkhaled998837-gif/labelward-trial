"""Row shapes and narrowing helpers for store_batches.

The TypedDicts name every stored column the batch methods return,
checked against store_core_schema; the helpers narrow stored JSON
and parsed import items field by field instead of assuming shapes.
Behavior unchanged.
"""

import json
import sqlite3
from typing import TypedDict

from .import_common import ImportedAnnotation
from .store_common import StoreError


class BatchRow(TypedDict):
    """One batches table row, as get_batch returns it: the stored
    columns with label_set_json read back as label_set, plus the
    project name and item count the screens show."""

    id: int
    name: str
    task_type: str
    source_format: str
    box_coord: str | None
    overlap_count: int | None
    quality_bar_percent: float | None
    quality_bar_set_by: str | None
    content_hash: str | None
    label_from_name: str | None
    instruction_version_id: int | None
    project_id: int | None
    created_at: str
    recorded_date: str | None
    label_set: list[str]
    project_name: str | None
    item_count: int
    archived_at: str | None
    archived_by: str | None
    archive_reason: str | None


class ItemRow(TypedDict):
    """One items table row, as list_items/get_item return it:
    metadata_json (and source_json on get_item) read back as
    metadata/source; a list row carries source None."""

    id: int
    batch_id: int
    external_id: str
    text: str | None
    image: str | None
    width: float | None
    height: float | None
    position: int
    metadata: dict[str, object]
    source: dict[str, object] | None


class ImportReportBase(TypedDict):
    """The import-report fields every reader carries."""

    batch_id: int | None
    batch_name: str
    source_format: str
    records_read: int
    records_imported: int
    records_rejected: int
    annotations_read: int
    annotations_imported: int
    annotations_rejected: int
    annotations_cancelled: int
    content_hash: str | None
    delimiter: str | None
    encoding: str | None
    created_at: str
    errors: list[str]
    warnings: list[str]


class ImportReportRow(ImportReportBase):
    """One import_reports table row, as get_import_report returns
    it: errors_json/warnings_json read back as errors/warnings."""

    id: int
    reversed_at: str | None


class _StoredAnnotation(TypedDict):
    """One imported answer as stored: label (None on a cancelled
    annotation never reaches here), its box set, and the source
    record's extra fields kept from import."""

    label: str | None
    bbox: list[float] | None
    coord: str | None
    extra: dict[str, object]


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _opt_float(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _str_list(text: str, what: str) -> list[str]:
    loaded: object = json.loads(text)
    if not isinstance(loaded, list) or not all(
        isinstance(entry, str) for entry in loaded
    ):
        raise StoreError(
            f"the stored {what} is not a list of text; nothing was changed"
        )
    return [str(entry) for entry in loaded]


def _str_dict(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise StoreError(f"{what} is not a set of named fields; nothing was imported")
    return {str(key): entry for key, entry in value.items()}


def _imported_annotations(item: dict[str, object]) -> list[ImportedAnnotation]:
    """The checked annotations one parsed item carries.

    The parsers build these; a parse result built elsewhere with a
    different shape is refused naming the task instead of crashing
    the import partway through.
    """
    raw = item.get("annotations")
    if not isinstance(raw, list):
        raise StoreError(
            f"task {item.get('external_id')!r} carries no annotation list; "
            "0 imported, nothing was imported"
        )
    annotations: list[ImportedAnnotation] = []
    for entry in raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("annotator"), str):
            raise StoreError(
                f"task {item.get('external_id')!r} carries an annotation "
                "with no annotator name; 0 imported, nothing was imported"
            )
        bbox = entry.get("bbox")
        annotations.append(
            {
                "annotator": str(entry["annotator"]),
                "label": _opt_str(entry.get("label")),
                "bbox": (
                    [float(value) for value in bbox]
                    if isinstance(bbox, list)
                    and all(
                        isinstance(value, (int, float)) and not isinstance(value, bool)
                        for value in bbox
                    )
                    else None
                ),
                "coord": _opt_str(entry.get("coord")),
                "cancelled": bool(entry.get("cancelled")),
                "extra": _str_dict(entry.get("extra") or {}, "annotation extra fields"),
            }
        )
    return annotations


def _import_report_row(row: sqlite3.Row) -> ImportReportRow:
    return {
        "id": int(row["id"]),
        "batch_id": _opt_int(row["batch_id"]),
        "batch_name": str(row["batch_name"]),
        "source_format": str(row["source_format"]),
        "records_read": int(row["records_read"]),
        "records_imported": int(row["records_imported"]),
        "records_rejected": int(row["records_rejected"]),
        "annotations_read": int(row["annotations_read"]),
        "annotations_imported": int(row["annotations_imported"]),
        "annotations_rejected": int(row["annotations_rejected"]),
        "annotations_cancelled": int(row["annotations_cancelled"]),
        "content_hash": _opt_str(row["content_hash"]),
        "delimiter": _opt_str(row["delimiter"]),
        "encoding": _opt_str(row["encoding"]),
        "reversed_at": _opt_str(row["reversed_at"]),
        "created_at": str(row["created_at"]),
        "errors": _str_list(str(row["errors_json"]), "import report errors"),
        "warnings": _str_list(str(row["warnings_json"]), "import report warnings"),
    }
