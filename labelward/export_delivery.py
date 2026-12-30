"""Making a delivery: format registry and the recorded delivery.

Delivery rules: a task with no final label, or with rework still open, is
never silently dropped. Delivery is blocked with the counts, unless the
QA lead explicitly excludes those tasks; the exclusion, with each task id
and reason, is written into the quality report and the delivery record.
Exporting the same batch state twice gives identical batch files; the
quality report differs at most in its generation date.
"""

from .export_common import _slug
from .export_formats import (
    _check_delivery,
    delivery_plan,
    export_coco,
    export_csv,
    export_label_studio,
)
from .export_quality import quality_report, quality_report_json
from .export_types import Excluded, ExportStore
from .store_batches_types import BatchRow
from .store_common import StoreError, check_no_control_chars, check_text_length
from .store_delivery_types import DeliveryContentRow, DeliveryVersionRow
from .store_quality_agreement import ItemStateRow


class DeliveryResult(DeliveryContentRow, total=False):
    """A recorded delivery; already_done marks the identical-state
    return that recorded nothing new."""

    already_done: bool


FORMATS: dict[str, tuple[str, str]] = {
    "label_studio": ("label-studio.json", "application/json"),
    "csv": ("final.csv", "text/csv; charset=utf-8"),
    "coco": ("coco.json", "application/json"),
    "report": ("quality-report.md", "text/markdown; charset=utf-8"),
    "report_json": ("quality-report.json", "application/json"),
}


def _content_for_format(
    store: ExportStore,
    batch_id: int,
    fmt: str,
    deliverable: list[ItemStateRow],
    excluded: Excluded,
    delivery_version: int | None = None,
) -> bytes:
    if fmt == "label_studio":
        return export_label_studio(store, batch_id, deliverable)
    if fmt == "csv":
        return export_csv(store, batch_id, deliverable)
    if fmt == "coco":
        return export_coco(store, batch_id, deliverable)
    if fmt == "report":
        return quality_report(
            store, batch_id, excluded, delivery_version=delivery_version
        )
    return quality_report_json(
        store, batch_id, excluded, delivery_version=delivery_version
    )


def _versioned_filename(batch: BatchRow, fmt: str, version_no: int | None) -> str:
    suffix, _ = FORMATS[fmt]
    if version_no and version_no > 1:
        return f"{_slug(batch)}-v{version_no}-{suffix}"
    return f"{_slug(batch)}-{suffix}"


def make_delivery(
    store: ExportStore,
    batch_id: int,
    fmt: str,
    exclude_unfinished: bool = False,
    note: str | None = None,
    created_by: str | None = None,
    _version: DeliveryVersionRow | None = None,
    recorded_date: str | None = None,
) -> DeliveryResult:
    """Build a delivery file and record it as a frozen snapshot.

    The file joins the current delivery version when the final
    state is unchanged; a changed final state starts the next
    version beside the old files, which stay byte-identical.
    """
    # Checked here, at the final step, before the already-delivered
    # return below can silently ignore a newly typed note.
    check_text_length(note, "delivery note")
    check_no_control_chars(note or "", "delivery note", allow_newlines=True)
    check_no_control_chars(created_by or "", "who delivered this")
    if fmt not in FORMATS:
        raise StoreError(f"unknown delivery format {fmt!r}")
    batch = store.get_batch(batch_id)
    if not batch:
        raise StoreError("batch not found")
    if fmt == "coco" and batch["task_type"] != "detection":
        raise StoreError(
            "COCO delivery is for image work with boxes; this batch is "
            f"{batch['task_type']} and has no image boxes to export. "
            "Deliver Label Studio JSON or CSV instead"
        )
    quality, deliverable, blocked = delivery_plan(store, batch_id)
    excluded = _check_delivery(deliverable, blocked, exclude_unfinished)
    signature = store.delivery_signature(batch_id)
    current = store.current_delivery_version(batch_id)
    if (
        _version is None
        and current
        and current["snapshot"].get("signature") == signature
    ):
        for existing in store.list_deliveries(batch_id):
            if existing["format"] == fmt and existing["version_id"] == current["id"]:
                found = store.get_delivery(existing["id"])
                if found is None:
                    raise StoreError("recorded delivery not found")
                return DeliveryResult(**found, already_done=True)
    # The version the content is labelled with: the caller's frozen
    # version, the current one when the state is unchanged, or the
    # next number (ensured below before anything is recorded).
    version: DeliveryVersionRow | None = _version
    if (
        version is None
        and current
        and current["snapshot"].get("signature")
        in (
            None,
            signature,
        )
    ):
        version = current
    if version is not None:
        version_no = version["version_no"]
    elif current:
        version_no = (
            max(v["version_no"] for v in store.list_delivery_versions(batch_id)) + 1
        )
    else:
        version_no = 1
    content = _content_for_format(
        store,
        batch_id,
        fmt,
        deliverable,
        excluded,
        delivery_version=version_no,
    )
    if _version is None:
        version = store.ensure_delivery_version(
            batch_id,
            signature,
            reason=note,
            created_by=created_by,
            recorded_date_value=recorded_date,
        )
    if version is None:
        raise StoreError("delivery version not found; nothing was recorded")
    filename = _versioned_filename(batch, fmt, version["version_no"])
    delivery_id = store.record_delivery(
        batch_id,
        fmt,
        filename,
        content,
        len(deliverable),
        excluded,
        note=note,
        created_by=created_by,
        version=version,
        recorded_date_value=recorded_date,
    )
    recorded = store.get_delivery(delivery_id)
    if recorded is None:
        raise StoreError("recorded delivery not found")
    return DeliveryResult(**recorded, already_done=False)
