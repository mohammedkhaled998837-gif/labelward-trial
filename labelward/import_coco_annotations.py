"""Annotation conversion into COCO image items."""

from .import_coco_checks import _keypoints_fault, _segmentation_fault
from .import_common import (
    ImportedAnnotation,
    ImportResult,
    _dedupe_annotations,
    _id_text,
    _is_number,
    _validate_annotation,
    extra_fields_fault,
    field_fault,
    id_control_char,
    required,
)


def _coco_annotations_into_items(
    out: ImportResult,
    coco_annotations: list[object],
    items_by_image: dict[
        str,
        tuple[dict[str, object], list[ImportedAnnotation], float | None, float | None],
    ],
    categories: dict[str, str],
    labels: list[str],
    existing_annotator: str | None,
) -> None:
    """Convert COCO annotations into their image items, in place."""
    seen_ann_ids: set[str] = set()
    keypoints_set_aside = 0
    extra_set_aside = 0
    for index, ann in enumerate(coco_annotations, start=1):
        where = f"annotation record {index}"
        if isinstance(ann, dict) and ann.get("id") is not None:
            where = f"annotation record {index} (id {ann['id']})"
        if not isinstance(ann, dict):
            out["errors"].append(f"{where}: not an object; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        # References are ids too: image_id true would match image 1
        # and category_id 1.0 category 1 by Python equality, landing
        # the box on a task/category the file never named.
        bad_ref = next(
            (
                field
                for field in ("id", "image_id", "category_id")
                if ann.get(field) is not None and _id_text(ann[field]) is None
            ),
            None,
        )
        if bad_ref is not None:
            control = id_control_char(ann[bad_ref])
            if control is not None:
                out["errors"].append(
                    f"{where}: {bad_ref} contains control character "
                    f"U+{ord(control):04X}; remove it in the source "
                    "file; annotation rejected"
                )
            else:
                out["errors"].append(
                    f"{where}: {bad_ref} {ann[bad_ref]!r} is not a "
                    "string or whole number; annotation rejected"
                )
            out["annotations_rejected"] += 1
            continue
        if ann.get("id") is not None:
            ann_id = required(_id_text(ann["id"]), "checked annotation id")
            if ann_id in seen_ann_ids:
                out["errors"].append(
                    f"{where}: duplicate annotation id {ann['id']!r}; rejected"
                )
                out["annotations_rejected"] += 1
                continue
            seen_ann_ids.add(ann_id)
        found = items_by_image.get(_id_text(ann.get("image_id")) or "")
        if found is None:
            out["errors"].append(
                f"{where}: image_id {ann.get('image_id')!r} matches no "
                "imported image; annotation rejected"
            )
            out["annotations_rejected"] += 1
            continue
        item, item_annotations, image_width, image_height = found
        label = categories.get(_id_text(ann.get("category_id")) or "")
        if label is None:
            out["errors"].append(
                f"{where}: category_id {ann.get('category_id')!r} matches no "
                "category; annotation rejected"
            )
            out["annotations_rejected"] += 1
            continue
        if ann.get("bbox") is None:
            out["errors"].append(f"{where}: missing bbox; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        # iscrowd/area are read as written: COCO defines iscrowd
        # as the whole number 0 or 1 and area as a number. A
        # string "0" used to draw a false crowd warning by
        # truthiness, and 2/true/"100"/-5 were stored unchecked
        # and travelled into delivery.
        iscrowd = ann.get("iscrowd", 0)
        if field_fault(iscrowd, "whole", choices=(0, 1)) is not None:
            out["errors"].append(
                f"{where}: iscrowd {iscrowd!r} is not the whole "
                "number 0 or 1; annotation rejected"
            )
            out["annotations_rejected"] += 1
            continue
        area_value = ann.get("area")
        if field_fault(area_value, "number", minimum=0) is not None:
            out["errors"].append(
                f"{where}: area {area_value!r} is not a number "
                "that is not negative; annotation rejected"
            )
            out["annotations_rejected"] += 1
            continue
        # Segmentation is read as written too: it used to be
        # stored and carried into delivery unchecked, so a string,
        # a broken polygon, or an RLE dict with negative counts
        # travelled as a segmentation nobody wrote.
        fault = _segmentation_fault(ann.get("segmentation"))
        if fault is not None:
            out["errors"].append(f"{where}: {fault}; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        # Keypoints are read as written too: they used to be
        # dropped in silence while the box imported, so a
        # person-keypoints file lost its keypoints unnamed.
        keypoint_fault, keypoints_aside = _keypoints_fault(ann)
        if keypoint_fault is not None:
            out["errors"].append(f"{where}: {keypoint_fault}; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        # Extra fields beyond the ones the batch stores are read
        # as written too: they used to be dropped in silence while
        # the box imported, so a clean note or score never reached
        # the lead and a control character inside one was not even
        # read. A control character in an extra field name or
        # string value rejects the annotation by field path; clean
        # extras are named in one summary warning as set aside.
        known_fields = {
            "id",
            "image_id",
            "category_id",
            "bbox",
            "iscrowd",
            "area",
            "segmentation",
            "keypoints",
            "num_keypoints",
        }
        extra_fault_tuple, _non_null_extra = extra_fields_fault(ann, known_fields)
        has_extra = any(key not in known_fields for key in ann)
        if extra_fault_tuple is not None:
            path, control, is_name = extra_fault_tuple
            if is_name:
                extra_fault = (
                    f"field name contains control character U+{ord(control):04X}"
                )
            else:
                extra_fault = f"{path} contains control character U+{ord(control):04X}"
            out["errors"].append(f"{where}: {extra_fault}; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        if iscrowd:
            out["warnings"].append(
                f"{where}: crowd annotation (iscrowd=1) on image "
                f"{item['external_id']} imported as an ordinary box; check it "
                "in adjudication"
            )
        # Annotations exist here, so the early refusal above has
        # already established the annotator was named.
        checked, error = _validate_annotation(
            where,
            required(existing_annotator, "annotator name for COCO annotations"),
            label,
            labels,
            ann.get("bbox"),
            "pixels",
            extra={
                "area": ann.get("area"),
                "segmentation": ann.get("segmentation"),
                "iscrowd": ann.get("iscrowd", 0),
                "source_annotation_id": ann.get("id"),
            },
            image_width=image_width,
            image_height=image_height,
        )
        if error:
            out["errors"].append(error + "; annotation rejected")
            out["annotations_rejected"] += 1
            continue
        checked = required(checked, "checked COCO annotation")
        area = ann.get("area")
        box = checked["bbox"]
        if (
            isinstance(area, (int, float))
            and _is_number(area)
            and box is not None
            and abs(area - box[2] * box[3]) > 0.01
        ):
            out["warnings"].append(
                f"{where}: area {area} does not equal width x height "
                f"{box[2] * box[3]:g}; box kept as given"
            )
        item_annotations.append(checked)
        out["annotations_imported"] += 1
        if keypoints_aside:
            keypoints_set_aside += 1
        if has_extra:
            extra_set_aside += 1
    for item, item_annotations, _width, _height in items_by_image.values():
        before = len([a for a in item_annotations if not a["cancelled"]])
        deduped = _dedupe_annotations(
            out, f"image id {item['external_id']}", item_annotations
        )
        item["annotations"] = deduped
        after = len([a for a in deduped if not a["cancelled"]])
        out["annotations_imported"] -= before - after
        out["annotations_rejected"] += before - after
    if keypoints_set_aside:
        out["warnings"].append(
            f"{keypoints_set_aside} annotation(s) in the file "
            "carried keypoints that were set aside; the batch "
            "stores boxes only, so a COCO delivery writes no "
            "keypoints"
        )
    if extra_set_aside:
        out["warnings"].append(
            f"{extra_set_aside} annotation(s) in the file carried "
            "extra fields that were set aside; the batch stores "
            "boxes only, so a COCO delivery writes none of them"
        )
