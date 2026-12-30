"""Correcting a delivered final label, with preview and withdrawal."""

import os
import sqlite3
import tempfile

from .export_correction_diff import _correction_diff as _correction_diff
from .export_correction_diff import _final_text as _final_text
from .export_correction_diff import _month_period as _month_period
from .export_correction_diff import _validate_correction as _validate_correction
from .export_delivery import make_delivery
from .export_types import ExportStore, Row
from .pages.batches_item_types import CorrectionPreview
from .store import Store
from .store_admin_types import FinalCorrectionRow
from .store_common import (
    Annotation,
    StoreError,
)

# ------------------------------------------- correcting a delivered final
# Owner: the QA lead, on a new fact with a written reason. Preview
# runs the correction on a throwaway copy of the database (its own
# TMPDIR/DB) so the diff is named before saving and cancelling, or
# a blank fact/reason, changes nothing — hash proof in the tests.


def _clone_store(store: ExportStore) -> tuple[ExportStore, str]:
    fd, path = tempfile.mkstemp(
        prefix="labelward-correction-preview-", suffix=".sqlite3"
    )
    os.close(fd)
    target = sqlite3.connect(path)
    try:
        store.db.backup(target)
    finally:
        target.close()
    return Store(path), path


def preview_final_correction(
    store: ExportStore,
    item_id: int,
    new_annotations: list[Annotation],
    new_fact: str | None,
    reason: str | None,
    corrected_by: str | None,
) -> CorrectionPreview:
    (item, batch, state, new_annotations, new_fact, reason, corrected_by) = (
        _validate_correction(
            store, item_id, new_annotations, new_fact, reason, corrected_by
        )
    )
    clone, clone_path = _clone_store(store)
    try:
        clone.apply_corrected_final(
            item_id, new_annotations, f"{reason} New fact: {new_fact}", corrected_by
        )
        diff = _correction_diff(
            store, clone, batch, item, state["final"], new_annotations
        )
    finally:
        clone.close()
        if os.path.exists(clone_path):
            os.remove(clone_path)
    current = store.current_delivery_version(batch["id"])
    return {
        "item": item,
        "batch": batch,
        "previous_final": state["final"],
        "previous_version_no": current["version_no"] if current else 1,
        "version_no": max(
            v["version_no"] for v in store.list_delivery_versions(batch["id"])
        )
        + 1,
        "new_annotations": new_annotations,
        "new_fact": new_fact,
        "reason": reason,
        "corrected_by": corrected_by,
        "affected_batches": [batch["name"]],
        "affected_month": diff["period"],
        "diff": diff,
        "diff_lines": diff["lines"],
    }


def correct_final(
    store: ExportStore,
    item_id: int,
    new_annotations: list[Annotation],
    new_fact: str | None,
    reason: str | None,
    corrected_by: str | None,
    recorded_date: str | None = None,
) -> FinalCorrectionRow:
    preview = preview_final_correction(
        store, item_id, new_annotations, new_fact, reason, corrected_by
    )
    item, batch = preview["item"], preview["batch"]
    old_version = store.current_delivery_version(batch["id"])
    if old_version is None:
        raise StoreError(
            "this batch has no current delivery version to correct "
            "beside; nothing was changed"
        )
    existing_formats = {
        d["format"]
        for d in store.list_deliveries(batch["id"])
        if d["version_no"] == old_version["version_no"]
    }
    required = {"csv", "report", "report_json"}
    if batch["task_type"] == "detection":
        required.add("coco")
    formats = sorted(existing_formats | required)
    # One press, one transaction: baseline freeze, decision,
    # correction record, new delivery version and its files
    # commit together or not at all.
    with store.atomic("correcting the final label"):
        # Freeze any missing baseline files into the old version first,
        # so version N and N+1 hold the same set beside each other.
        for fmt in formats:
            if fmt not in existing_formats:
                make_delivery(
                    store,
                    batch["id"],
                    fmt,
                    exclude_unfinished=True,
                    note="Frozen baseline before final correction.",
                    created_by=corrected_by,
                    _version=old_version,
                )
        previous_snapshot = store.final_snapshot(item_id)
        store.apply_corrected_final(
            item_id,
            preview["new_annotations"],
            f"{preview['reason']} New fact: {preview['new_fact']}",
            preview["corrected_by"],
        )
        correction = store.record_final_correction(
            item,
            previous_snapshot,
            preview["previous_version_no"],
            preview["new_annotations"],
            preview["new_fact"],
            preview["reason"],
            preview["corrected_by"],
            preview["version_no"],
            preview["diff"],
            {
                "batches": preview["affected_batches"],
                "month": preview["affected_month"],
            },
            recorded_date_value=recorded_date,
        )
        version = store.ensure_delivery_version(
            batch["id"],
            store.delivery_signature(batch["id"]),
            reason=f"Correction of task {item['external_id']}: {reason}",
            created_by=corrected_by,
            kind="correction",
            correction_id=correction["id"],
            force_new=True,
            recorded_date_value=recorded_date,
        )
        created: list[Row] = []
        for fmt in formats:
            delivery = make_delivery(
                store,
                batch["id"],
                fmt,
                exclude_unfinished=True,
                # The new fact itself is recorded in the correction
                # record and adjudication reason; embedding it here
                # could push this internally composed note over the
                # delivery-note cap after the correction has applied.
                note=(
                    f"Corrected delivery version {version['version_no']}: "
                    f"task {item['external_id']} final corrected."
                ),
                created_by=corrected_by,
                _version=version,
            )
            created.append(
                {
                    "format": fmt,
                    "delivery_id": delivery["id"],
                    "filename": delivery["filename"],
                    "sha256": delivery["sha256"],
                }
            )
        store.update_delivery_version_snapshot(
            version["id"], {"correction_id": correction["id"], "files": created}
        )
    recorded = store.get_final_correction(correction["id"])
    if recorded is None:
        raise StoreError("recorded correction not found")
    return recorded


def withdraw_final_correction(
    store: ExportStore, correction_id: int, reason: str, actor: str
) -> FinalCorrectionRow:
    withdrawn = store.withdraw_final_correction(correction_id, reason, actor)
    if withdrawn is None:
        raise StoreError("correction not found; nothing was changed")
    return withdrawn
