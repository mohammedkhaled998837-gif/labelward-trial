"""Delivery file formats: Label Studio JSON, CSV, and COCO JSON.

Format sources (see docs/sources.md):
- Label Studio JSON: https://labelstud.io/guide/export.html
- COCO JSON: https://cocodataset.org/dataset/format-data.htm
"""

import io
import json
from typing import Protocol

from .csv_writer import csv_writer
from .export_common import _final_by_labeler_id, _json_value, _original_metadata
from .export_types import Excluded, ExportStore
from .store_common import StoreError, _csv_cell
from .store_quality_agreement import ItemStateRow
from .store_quality_types import QualityReportRow


class _QualityStore(Protocol):
    """The store surface delivery_plan reads: the quality report."""

    def quality(self, batch_id: int) -> QualityReportRow: ...


def delivery_plan(
    store: _QualityStore, batch_id: int
) -> tuple[QualityReportRow, list[ItemStateRow], list[tuple[ItemStateRow, str]]]:
    """Split tasks into deliverable and blocked, with reasons."""
    quality = store.quality(batch_id)
    deliverable: list[ItemStateRow] = []
    blocked: list[tuple[ItemStateRow, str]] = []
    for state in quality["states"]:
        open_rework = [a for a in state["open_assignments"] if a["status"] == "rework"]
        exclusion = state["exclusion"]
        if exclusion:
            # Excluded by an explicit, recorded decision: listed in the
            # report, and it does not block delivery of the rest.
            blocked.append(
                (
                    state,
                    "excluded: "
                    + exclusion["reason"]
                    + f" (by {exclusion['excluded_by']})",
                )
            )
        elif state["final"] is not None and not open_rework:
            deliverable.append(state)
        elif open_rework:
            blocked.append((state, "rework open"))
        else:
            blocked.append((state, state["no_final_reason"] or "no final label"))
    return quality, deliverable, blocked


def _check_delivery(
    deliverable: list[ItemStateRow],
    blocked: list[tuple[ItemStateRow, str]],
    exclude_unfinished: bool,
) -> Excluded:
    undecided = [
        (state, reason)
        for state, reason in blocked
        if not reason.startswith("excluded:")
    ]
    if undecided and not exclude_unfinished:
        blocked = undecided
        reasons: dict[str, int] = {}
        for _, reason in blocked:
            reasons[reason] = reasons.get(reason, 0) + 1
        detail = ", ".join(
            f"{count} x {reason}" for reason, count in sorted(reasons.items())
        )
        raise StoreError(
            f"delivery blocked: {len(blocked)} task(s) cannot be delivered "
            f"yet ({detail}). Finish them, or explicitly exclude them; "
            "excluded tasks are listed in the quality report"
        )
    if not deliverable:
        raise StoreError(
            "0 tasks can be delivered; nothing was exported. A delivery "
            "with no final labels is not a success"
        )
    return [
        {"external_id": state["item"]["external_id"], "reason": reason}
        for state, reason in blocked
    ]


def _export_ids(deliverable: list[ItemStateRow]) -> list[tuple[int, bool]]:
    """Numeric ids for a delivery file, without losing task identity.

    Only a canonical ASCII decimal id of safe length (no leading zeros,
    at most 18 digits) becomes the numeric id itself: ``int()`` on other
    digit strings either raises (superscripts), hits the integer-string
    limit (thousands of digits), or silently rewrites the identity
    (Arabic-Indic digits, leading zeros) into a collision with another
    task. Every other task keeps its exact external id in the file and
    gets a sequential numeric id that cannot collide with a converted
    one. Returns a list of ``(numeric_id, converted)`` per task.
    """
    converted: list[int | None] = []
    for state in deliverable:
        external_id = state["item"]["external_id"]
        if (
            external_id.isascii()
            and external_id.isdigit()
            and len(external_id) <= 18
            and str(int(external_id)) == external_id
        ):
            converted.append(int(external_id))
        else:
            converted.append(None)
    used = {value for value in converted if value is not None}
    result: list[tuple[int, bool]] = []
    sequential = 1
    for value in converted:
        if value is not None:
            result.append((value, True))
        else:
            while sequential in used:
                sequential += 1
            result.append((sequential, False))
            used.add(sequential)
            sequential += 1
    return result


def export_label_studio(
    store: ExportStore, batch_id: int, deliverable: list[ItemStateRow]
) -> bytes:
    batch = store.get_batch(batch_id)
    if batch is None:
        raise StoreError(f"batch {batch_id} not found; nothing was exported")
    from_name = batch.get("label_from_name") or "label"
    tasks: list[dict[str, object]] = []
    export_ids = _export_ids(deliverable)
    for index, state in enumerate(deliverable, start=1):
        item = state["item"]
        final = state["final"]
        data: dict[str, object] = {}
        if item["text"] is not None:
            data["text"] = item["text"]
        if item["image"] is not None:
            data["image"] = item["image"]
        data.update(_original_metadata(item))
        external_id = item["external_id"]
        task_id, converted = export_ids[index - 1]
        if not converted:
            data["external_id"] = external_id
        results: list[dict[str, object]] = []
        if final is None:
            raise StoreError(
                f"task {item['external_id']} has no final label; nothing was exported"
            )
        for ann_index, ann in enumerate(final["annotations"], start=1):
            bbox = ann.get("bbox")
            if bbox:
                if ann.get("coord") == "pixels" and item["width"] and item["height"]:
                    x = bbox[0] / item["width"] * 100
                    y = bbox[1] / item["height"] * 100
                    width = bbox[2] / item["width"] * 100
                    height = bbox[3] / item["height"] * 100
                else:
                    x, y, width, height = bbox
                extra = ann.get("extra") or {}
                result: dict[str, object] = {
                    "id": f"final-{index}-{ann_index}",
                    "from_name": from_name,
                    "to_name": "image",
                    "type": "rectanglelabels",
                    "original_width": item["width"],
                    "original_height": item["height"],
                    "value": {
                        "x": x,
                        "y": y,
                        "width": width,
                        "height": height,
                        "rotation": _json_value(extra.get("rotation") or 0),
                        "rectanglelabels": [ann["label"]],
                    },
                }
                if extra.get("source"):
                    result["source"] = _json_value(extra["source"])
                results.append(result)
            else:
                results.append(
                    {
                        "id": f"final-{index}-{ann_index}",
                        "from_name": from_name,
                        "to_name": "text",
                        "type": "choices",
                        "value": {"choices": [ann["label"]]},
                    }
                )
        completed_by, completed_by_name = _final_by_labeler_id(state)
        tasks.append(
            {
                "id": task_id,
                "data": data,
                "annotations": [
                    {
                        "id": index,
                        "completed_by": completed_by,
                        "completed_by_name": completed_by_name,
                        "was_cancelled": False,
                        "ground_truth": False,
                        "result": results,
                    }
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks, ensure_ascii=False, indent=2).encode("utf-8")


def export_csv(
    store: ExportStore, batch_id: int, deliverable: list[ItemStateRow]
) -> bytes:
    metadata_keys: list[str] = []
    for state in deliverable:
        for key in _original_metadata(state["item"]):
            if key not in metadata_keys:
                metadata_keys.append(key)
    fixed_headers = [
        "task_id",
        "text",
        "image",
        "final_label",
        "provenance",
        "adjudication_reason",
        "final_by",
    ]
    # A source column kept as metadata can carry the same name as a
    # fixed delivery column (a source "final_label" guess beside the
    # real final). Writing both under one header would let a reader
    # by header name take the source value for the final, so a
    # colliding metadata header is renamed, never dropped.
    metadata_headers: list[str] = []
    used_headers = {header.strip().casefold() for header in fixed_headers}
    for key in metadata_keys:
        header = key
        while header.strip().casefold() in used_headers:
            header = f"metadata_{header.strip()}"
        metadata_headers.append(header)
        used_headers.add(header.strip().casefold())
    output = io.StringIO()
    writer = csv_writer(output, lineterminator="\n")
    writer.writerow([_csv_cell(cell) for cell in fixed_headers + metadata_headers])
    for state in deliverable:
        item, final = state["item"], state["final"]
        if final is None:
            raise StoreError(
                f"task {item['external_id']} has no final label; nothing was exported"
            )
        metadata = _original_metadata(item)
        writer.writerow(
            [
                _csv_cell(cell)
                for cell in [
                    item["external_id"],
                    item["text"] or "",
                    item["image"] or "",
                    final["label"] or "",
                    final["provenance"],
                    final["reason"] if final["provenance"] == "adjudicated" else "",
                    final["by"] or "",
                ]
                + [metadata.get(key, "") for key in metadata_keys]
            ]
        )
    return output.getvalue().encode("utf-8")


def export_coco(
    store: ExportStore, batch_id: int, deliverable: list[ItemStateRow]
) -> bytes:
    batch = store.get_batch(batch_id)
    if batch is None:
        raise StoreError(f"batch {batch_id} not found; nothing was exported")
    if batch["task_type"] != "detection":
        raise StoreError(
            "COCO delivery is for image work with boxes; this batch is "
            f"{batch['task_type']} and has no image boxes to export. "
            "Deliver Label Studio JSON or CSV instead"
        )
    categories: list[dict[str, object]] = [
        {"id": i, "name": label, "supercategory": ""}
        for i, label in enumerate(batch["label_set"], start=1)
    ]
    category_ids = {c["name"]: c["id"] for c in categories}
    images: list[dict[str, object]] = []
    annotations: list[dict[str, object]] = []
    problems: list[str] = []
    annotation_id = 1
    export_ids = _export_ids(deliverable)
    for index, state in enumerate(deliverable, start=1):
        item, final = state["item"], state["final"]
        if not item["image"]:
            problems.append(f"task {item['external_id']}: no image")
            continue
        image_id, converted = export_ids[index - 1]
        image: dict[str, object] = {
            "id": image_id,
            "file_name": item["image"],
            "width": item["width"],
            "height": item["height"],
        }
        if not converted:
            image["external_id"] = item["external_id"]
        metadata = _original_metadata(item)
        for key in ("license", "flickr_url", "coco_url", "date_captured"):
            if key in metadata:
                image[key] = metadata[key]
        images.append(image)
        if final is None:
            problems.append(f"task {item['external_id']}: no final label")
            continue
        for ann in final["annotations"]:
            if not ann.get("bbox"):
                problems.append(
                    f"task {item['external_id']}: final label "
                    f"{ann['label']!r} has no box"
                )
                continue
            bbox = ann.get("bbox") or []
            if ann.get("coord") == "percent":
                if not item["width"] or not item["height"]:
                    problems.append(
                        f"task {item['external_id']}: box is in percent "
                        "but the image dimensions are unknown, so pixels "
                        "cannot be computed"
                    )
                    continue
                bbox = [
                    bbox[0] / 100 * item["width"],
                    bbox[1] / 100 * item["height"],
                    bbox[2] / 100 * item["width"],
                    bbox[3] / 100 * item["height"],
                ]
            extra = ann.get("extra") or {}
            converted = ann.get("coord") == "percent"
            annotations.append(
                {
                    "id": annotation_id,
                    "image_id": image_id,
                    "category_id": category_ids[ann["label"]],
                    # Carried as given from the source file when present
                    # (segmentation area need not equal width x height);
                    # only a box drawn here gets the computed area.
                    "segmentation": _json_value(extra.get("segmentation") or []),
                    "area": (
                        _json_value(extra["area"])
                        if extra.get("area") is not None and not converted
                        else bbox[2] * bbox[3]
                    ),
                    "bbox": bbox,
                    "iscrowd": _json_value(extra.get("iscrowd") or 0),
                }
            )
            annotation_id += 1
    if problems:
        raise StoreError("COCO delivery blocked: " + "; ".join(problems))
    info: dict[str, object] = {
        "description": batch["name"],
        "version": "1.0",
        "year": int(batch["created_at"][:4]),
        "date_created": batch["created_at"][:10],
    }
    payload: dict[str, object] = {
        "info": info,
        "licenses": [],
        "images": images,
        "annotations": annotations,
        "categories": categories,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
