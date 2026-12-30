"""Row shapes for store_delivery.

The TypedDicts name every stored column the delivery methods
return, checked against store_core_schema plus the store.py
migrations (recorded_date, version_id, version_no); the *_json
columns read back without the suffix, validated field by field so
a malformed stored record is refused named instead of crashing
later. Behavior unchanged.
"""

import json
import sqlite3
from typing import TypedDict

from .store_admin_types import FinalCorrectionRow, PreviousSnapshotRow
from .store_common import StoreError
from .store_quality_agreement import (
    AcceptedSingleRow,
    AdjudicationRow,
    FinalRow,
)
from .store_work_submit import StoredAnnotation, _annotations


class SignatureEntry(TypedDict):
    """One task in a frozen delivery signature
    (store_delivery.delivery_signature)."""

    external_id: str
    final_label: str | None
    final_annotations: list[StoredAnnotation]
    provenance: str | None
    excluded: bool


class DeliveryVersionRow(TypedDict):
    """One delivery_versions row, snapshot_json read back as
    snapshot."""

    id: int
    batch_id: int
    version_no: int
    kind: str
    correction_id: int | None
    reason: str | None
    created_by: str | None
    created_at: str
    recorded_date: str | None
    supersedes_version_id: int | None
    status: str
    snapshot: dict[str, object]


class DeliveryFileBase(TypedDict):
    """The file fields every delivery row carries."""

    id: int
    format: str
    filename: str
    sha256: str
    delivered_count: int
    excluded_count: int
    note: str | None
    created_by: str | None
    created_at: str
    recorded_date: str | None
    supersedes_id: int | None


class DeliveryRow(DeliveryFileBase):
    """One deliveries row without its file content, as
    list_deliveries returns it."""

    batch_id: int
    excluded_json: str
    version_id: int | None
    version_no: int | None


class DeliveryContentRow(DeliveryRow):
    """One deliveries row with its frozen file content, as
    get_delivery returns it."""

    content: bytes


class AllDeliveryVersionRow4046(TypedDict):
    """One delivery_versions row with its batch name, as the
    all-batch delivery register reads it (no snapshot)."""

    batch_name: str
    id: int
    batch_id: int
    version_no: int
    kind: str
    reason: str | None
    created_by: str | None
    created_at: str
    recorded_date: str | None
    status: str


class AllDeliveryRow4046(DeliveryFileBase):
    """One deliveries row with its batch name and version kind and
    status, as the all-batch delivery register reads it."""

    batch_name: str
    batch_id: int
    version_no: int | None
    version_kind: str
    version_status: str
    version_reason: str | None


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _json_dict(text: object, what: str) -> dict[str, object]:
    loaded: object = json.loads(str(text or "{}"))
    if not isinstance(loaded, dict):
        raise StoreError(f"the stored {what} is not named fields; nothing was changed")
    return {str(key): value for key, value in loaded.items()}


def _req_str(fields: dict[str, object], key: str, what: str) -> str:
    value = fields.get(key)
    if not isinstance(value, str):
        raise StoreError(f"the stored {what} has no {key}; nothing was changed")
    return value


def _req_int(fields: dict[str, object], key: str, what: str) -> int:
    value = fields.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise StoreError(f"the stored {what} has no {key}; nothing was changed")
    return value


def _final_row(value: object) -> FinalRow | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise StoreError(
            "the stored correction snapshot final is not named "
            "fields; nothing was changed"
        )
    fields = {str(key): item for key, item in value.items()}
    annotations = fields.get("annotations") or []
    return {
        "label": _opt_str(fields.get("label")),
        "annotations": _annotations(json.dumps(annotations)),
        "provenance": _req_str(fields, "provenance", "correction snapshot final"),
        "reason": _opt_str(fields.get("reason")),
        "by": _opt_str(fields.get("by")),
    }


def _adjudication_row(value: object) -> AdjudicationRow | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise StoreError(
            "the stored correction snapshot adjudication is not "
            "named fields; nothing was changed"
        )
    fields = {str(key): item for key, item in value.items()}
    annotations = fields.get("final_annotations") or []
    return {
        "id": _req_int(fields, "id", "correction snapshot adjudication"),
        "item_id": _req_int(fields, "item_id", "correction snapshot adjudication"),
        "final_label": _opt_str(fields.get("final_label")),
        "reason": _req_str(fields, "reason", "correction snapshot adjudication"),
        "adjudicator": _req_str(
            fields, "adjudicator", "correction snapshot adjudication"
        ),
        "created_at": _req_str(
            fields, "created_at", "correction snapshot adjudication"
        ),
        "updated_at": _req_str(
            fields, "updated_at", "correction snapshot adjudication"
        ),
        "final_annotations": _annotations(json.dumps(annotations)),
    }


def _accepted_single_row(value: object) -> AcceptedSingleRow | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise StoreError(
            "the stored correction snapshot accepted single is not "
            "named fields; nothing was changed"
        )
    fields = {str(key): item for key, item in value.items()}
    return {
        "item_id": _req_int(fields, "item_id", "correction snapshot accepted single"),
        "accepted_by": _req_str(
            fields, "accepted_by", "correction snapshot accepted single"
        ),
        "reason": _req_str(fields, "reason", "correction snapshot accepted single"),
        "created_at": _req_str(
            fields, "created_at", "correction snapshot accepted single"
        ),
    }


def _previous_snapshot(text: object) -> PreviousSnapshotRow:
    fields = _json_dict(text, "correction snapshot")
    snapshot: PreviousSnapshotRow = {}
    if "final" in fields:
        snapshot["final"] = _final_row(fields["final"])
    if "adjudication" in fields:
        snapshot["adjudication"] = _adjudication_row(fields["adjudication"])
    if "accepted_single" in fields:
        snapshot["accepted_single"] = _accepted_single_row(fields["accepted_single"])
    return snapshot


def version_row(row: sqlite3.Row) -> DeliveryVersionRow:
    return {
        "id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "version_no": int(row["version_no"]),
        "kind": str(row["kind"]),
        "correction_id": _opt_int(row["correction_id"]),
        "reason": _opt_str(row["reason"]),
        "created_by": _opt_str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "recorded_date": _opt_str(row["recorded_date"]),
        "supersedes_version_id": _opt_int(row["supersedes_version_id"]),
        "status": str(row["status"]),
        "snapshot": _json_dict(row["snapshot_json"], "delivery version snapshot"),
    }


def delivery_row(row: sqlite3.Row) -> DeliveryRow:
    return {
        "id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "format": str(row["format"]),
        "filename": str(row["filename"]),
        "sha256": str(row["sha256"]),
        "delivered_count": int(row["delivered_count"]),
        "excluded_count": int(row["excluded_count"]),
        "excluded_json": str(row["excluded_json"]),
        "note": _opt_str(row["note"]),
        "created_by": _opt_str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "recorded_date": _opt_str(row["recorded_date"]),
        "supersedes_id": _opt_int(row["supersedes_id"]),
        "version_id": _opt_int(row["version_id"]),
        "version_no": _opt_int(row["version_no"]),
    }


def delivery_content_row(row: sqlite3.Row) -> DeliveryContentRow:
    content = row["content"]
    if not isinstance(content, bytes):
        raise StoreError(
            "the stored delivery file content is not bytes; nothing was changed"
        )
    return {**delivery_row(row), "content": content}


def correction_row(row: sqlite3.Row) -> FinalCorrectionRow:
    return {
        "id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "item_id": int(row["item_id"]),
        "external_id": str(row["external_id"]),
        "previous_provenance": _opt_str(row["previous_provenance"]),
        "previous_label": _opt_str(row["previous_label"]),
        "previous_reason": _opt_str(row["previous_reason"]),
        "previous_by": _opt_str(row["previous_by"]),
        "previous_version_no": int(row["previous_version_no"]),
        "new_label": _opt_str(row["new_label"]),
        "new_fact": str(row["new_fact"]),
        "reason": str(row["reason"]),
        "corrected_by": str(row["corrected_by"]),
        "created_at": str(row["created_at"]),
        "recorded_date": _opt_str(row["recorded_date"]),
        "version_no": int(row["version_no"]),
        "status": str(row["status"]),
        "withdrawn_by": _opt_str(row["withdrawn_by"]),
        "withdrawn_at": _opt_str(row["withdrawn_at"]),
        "withdraw_reason": _opt_str(row["withdraw_reason"]),
        "previous_annotations": _annotations(
            str(row["previous_annotations_json"] or "[]")
        ),
        "new_annotations": _annotations(str(row["new_annotations_json"] or "[]")),
        "previous_snapshot": _previous_snapshot(row["previous_snapshot_json"]),
        "diff": _json_dict(row["diff_json"], "correction diff"),
        "affected": _json_dict(row["affected_json"], "correction affected count"),
    }
