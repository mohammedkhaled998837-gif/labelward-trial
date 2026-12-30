"""COCO JSON import (see importers.py for the rules).

Format: https://cocodataset.org/dataset/format-data.htm
"""

from .import_coco_annotations import _coco_annotations_into_items
from .import_coco_checks import (
    _info_licenses_fault,
    _keypoints_fault,
    _segmentation_fault,
)
from .import_common import (
    MAX_LABEL_CHARS,
    ImportedAnnotation,
    ImportResult,
    _id_text,
    _load_json_import,
    _resolve_label,
    canonical_name,
    field_fault,
    id_control_char,
    identity_key,
    metadata_fault,
    read_date,
    required,
)

__all__ = [
    "_info_licenses_fault",
    "_keypoints_fault",
    "_segmentation_fault",
    "parse_coco",
]


def parse_coco(
    content: str,
    label_set: list[str] | None = None,
    task_type: str = "detection",
    existing_annotator: str | None = None,
    date_order: str = "unambiguous",
) -> ImportResult:
    out, data = _load_json_import(content)
    if data is None:
        return out
    if not isinstance(data, dict):
        out["errors"].append(
            "top level is not an object; COCO JSON has images, annotations, "
            "and categories; nothing was imported"
        )
        return out
    fault, set_aside = _info_licenses_fault(data)
    if fault is not None:
        out["errors"].append(f"{fault}; nothing was imported")
        return out
    sections: dict[str, list[object]] = {}
    for key in ("images", "annotations", "categories"):
        section = data.get(key)
        if isinstance(section, list):
            sections[key] = section
        else:
            out["errors"].append(f"missing or invalid {key!r} list in COCO file")
    if out["errors"]:
        return out
    images = sections["images"]
    coco_annotations = sections["annotations"]
    if not images:
        out["errors"].append("COCO file contains no images; nothing was imported")
        return out

    categories: dict[str, str] = {}
    labels: list[str] = []
    supercategories_set_aside = 0
    for index, cat in enumerate(sections["categories"], start=1):
        if (
            not isinstance(cat, dict)
            or cat.get("id") is None
            or cat.get("name") in (None, "")
        ):
            out["errors"].append(
                f"category {index}: missing id or name; category rejected"
            )
            continue
        if _id_text(cat["id"]) is None:
            control = id_control_char(cat["id"])
            if control is not None:
                out["errors"].append(
                    f"category {index}: category id contains control "
                    f"character U+{ord(control):04X}; remove it in the "
                    "source file; category rejected"
                )
            else:
                out["errors"].append(
                    f"category {index}: category id {cat['id']!r} is not "
                    "a string or whole number; category rejected"
                )
            continue
        if not isinstance(cat["name"], str):
            out["errors"].append(
                f"category {index}: category name {cat['name']!r} "
                "is not text; category rejected"
            )
            continue
        cat_id = required(_id_text(cat["id"]), "checked category id")
        if cat_id in categories:
            out["errors"].append(
                f"category {index}: duplicate category id {cat['id']!r}; rejected"
            )
            continue
        # Read the name as written: canonicalisation would silently
        # drop a whitespace control character (VT/FF/NEL) around it
        # and store the clean label, keep an internal one invisibly
        # in the label set, and turn a spaces-only name into an
        # empty label dropped later. Tab is allowed; it
        # canonicalises to a space.
        name_fault = field_fault(cat["name"], "text", blank_ok=True)
        control = name_fault["char"] if name_fault is not None else None
        if control is not None:
            out["errors"].append(
                f"category {index}: category name contains control "
                f"character U+{ord(control):04X}; remove it in the "
                "source file; category rejected"
            )
            continue
        cat_name = canonical_name(cat["name"])
        if not cat_name:
            out["errors"].append(
                f"category {index}: category name is blank once read; "
                "name the category in the source file; category rejected"
            )
            continue
        if len(cat_name) > MAX_LABEL_CHARS:
            out["errors"].append(
                f"category {index}: category name is {len(cat_name)} "
                f"characters; the limit is {MAX_LABEL_CHARS}; "
                "shorten it; category rejected"
            )
            continue
        # The supercategory is read as written too: it used to be
        # dropped in silence, never stored and written empty in a
        # COCO delivery, with nothing telling the lead part of the
        # file was set aside. A present value that is not text, or
        # carries a control character except tab, rejects the
        # category by name; a clean non-blank one is counted and
        # named in one summary warning below. Blank is the empty
        # value a COCO delivery itself writes, so it draws none.
        supercategory = cat.get("supercategory")
        super_fault = field_fault(supercategory, "text", blank_ok=True)
        if super_fault is not None and super_fault["reason"] == "not_text":
            out["errors"].append(
                f"category {index}: supercategory {supercategory!r} "
                "is not text; category rejected"
            )
            continue
        if super_fault is not None:
            control = required(
                super_fault["char"], "control character in a supercategory fault"
            )
            out["errors"].append(
                f"category {index}: supercategory contains control "
                f"character U+{ord(control):04X}; remove it in the "
                "source file; category rejected"
            )
            continue
        duplicate = next(
            (
                existing
                for existing in labels
                if identity_key(existing) == identity_key(cat_name)
            ),
            None,
        )
        if duplicate is not None:
            out["errors"].append(
                f"category {index}: duplicate category name "
                f"{cat['name']!r} is the same label as {duplicate!r} "
                "(identity ignores letter case, format characters, and whitespace "
                "characters); rejected"
            )
            continue
        categories[cat_id] = cat_name
        labels.append(cat_name)
        if isinstance(supercategory, str) and supercategory.strip(" \t"):
            supercategories_set_aside += 1
    out["labels_from_file"] = labels
    if supercategories_set_aside:
        out["warnings"].append(
            f"{supercategories_set_aside} category supercategorie(s) in "
            "the file were set aside; the label set stores category "
            "names only, so a COCO delivery writes an empty "
            "supercategory"
        )
    if label_set is not None and {identity_key(entry) for entry in label_set} != {
        identity_key(entry) for entry in labels
    }:
        out["errors"].append(
            "label set given at import "
            f"{sorted(label_set)} does not match the COCO categories "
            f"{sorted(labels)}; fix one of them and import again"
        )
        out["records_read"] = len(images)
        out["records_rejected"] = len(images)
        return out
    if label_set is not None:
        # Answers carry the label as the lead wrote it in the set.
        categories = {
            cat_id: _resolve_label(name, label_set) or name
            for cat_id, name in categories.items()
        }
        labels = [canonical_name(entry) for entry in label_set]

    # image id -> (item, its annotations, usable width, usable height);
    # the item dict is the one appended to the result, the typed
    # companions are how this parser keeps reading it back.
    items_by_image: dict[
        str,
        tuple[dict[str, object], list[ImportedAnnotation], float | None, float | None],
    ] = {}
    seen_ids: dict[str, str] = {}
    for index, image in enumerate(images, start=1):
        where = f"image record {index}"
        out["records_read"] += 1
        if not isinstance(image, dict) or image.get("id") is None:
            out["errors"].append(f"{where}: missing image id; record rejected")
            out["records_rejected"] += 1
            continue
        external_id = _id_text(image["id"])
        if external_id is None:
            control = id_control_char(image["id"])
            if control is not None:
                out["errors"].append(
                    f"{where}: image id contains control character "
                    f"U+{ord(control):04X}; remove it in the source "
                    "file; record rejected"
                )
            else:
                out["errors"].append(
                    f"{where}: image id {image['id']!r} is not a string "
                    "or whole number; record rejected"
                )
            out["records_rejected"] += 1
            continue
        where = f"image record {index} (id {external_id})"
        if identity_key(external_id) in seen_ids:
            out["errors"].append(
                f"{where}: duplicate image id {external_id!r} is the "
                f"same task as {seen_ids[identity_key(external_id)]!r} "
                "(identity ignores letter case, format characters, and whitespace "
                "characters); record rejected"
            )
            out["records_rejected"] += 1
            continue
        file_name = (
            image.get("file_name") or image.get("coco_url") or image.get("flickr_url")
        )
        if not file_name:
            out["errors"].append(f"{where}: missing file_name; record rejected")
            out["records_rejected"] += 1
            continue
        # The chosen name by the shared field rule: a control
        # character in it would be stored invisibly as the
        # task's image, and a spaces-only name is a blank image
        # nobody can open. Tab is allowed; the name is stored
        # exactly as written.
        name_fault = field_fault(file_name, "text")
        if name_fault is not None:
            if name_fault["reason"] == "not_text":
                out["errors"].append(
                    f"{where}: file_name {file_name!r} is not text; record rejected"
                )
            elif name_fault["reason"] == "control":
                control = required(
                    name_fault["char"], "control character in a file_name fault"
                )
                out["errors"].append(
                    f"{where}: file_name contains control character "
                    f"U+{ord(control):04X}; remove it in the source "
                    "file; record rejected"
                )
            else:
                out["errors"].append(
                    f"{where}: file_name is blank once read; name the "
                    "image file in the source file; record rejected"
                )
            out["records_rejected"] += 1
            continue
        # Dimensions are read as written: a present width/height
        # that is not a finite number above 0 used to draw only a
        # warning while the image imported with both dimensions
        # silently dropped, clean companion included, and a lone
        # dimension imported half a size.
        raw_width, raw_height = image.get("width"), image.get("height")
        bad_dimension = next(
            (
                (field, value)
                for field, value in (("width", raw_width), ("height", raw_height))
                if field_fault(value, "number", minimum=0, exclusive_minimum=True)
                is not None
            ),
            None,
        )
        if bad_dimension is not None:
            field, value = bad_dimension
            out["errors"].append(
                f"{where}: {field} {value!r} is not a finite number "
                "above 0; record rejected"
            )
            out["records_rejected"] += 1
            continue
        if (raw_width is None) != (raw_height is None):
            present, missing = (
                ("width", "height") if raw_width is not None else ("height", "width")
            )
            out["errors"].append(
                f"{where}: {present} {image[present]!r} has no {missing}; "
                "name both dimensions in the source file or neither; "
                "record rejected"
            )
            out["records_rejected"] += 1
            continue
        width: float | None = raw_width
        height: float | None = raw_height
        # License/date_captured are read as written too: the
        # license used to be copied into metadata unchecked and
        # carried into the COCO delivery export, and a present
        # blank date_captured was silently skipped while its
        # blank value stayed in metadata.
        license_value = image.get("license")
        if field_fault(license_value, "whole") is not None:
            out["errors"].append(
                f"{where}: license {license_value!r} is not a whole "
                "number; record rejected"
            )
            out["records_rejected"] += 1
            continue
        captured = image.get("date_captured")
        captured_fault = field_fault(captured, "text", check_control=False)
        if captured_fault is not None and captured_fault["reason"] == "not_text":
            out["errors"].append(
                f"{where}: date_captured {captured!r} is not text; record rejected"
            )
            out["records_rejected"] += 1
            continue
        if captured_fault is not None:
            out["errors"].append(
                f"{where}: date_captured is blank once read; name "
                "the capture date in the source file or remove it; "
                "record rejected"
            )
            out["records_rejected"] += 1
            continue
        metadata: dict[str, object] = {
            k: v
            for k, v in image.items()
            if k not in ("id", "file_name", "width", "height")
        }
        fault = metadata_fault("", metadata)
        if fault is not None:
            out["errors"].append(
                f"{where}: {fault}; remove it in the source file; record rejected"
            )
            out["records_rejected"] += 1
            continue
        if image.get("date_captured"):
            try:
                iso, how = read_date(image["date_captured"], date_order)
                metadata["date_captured_iso"] = iso
                metadata["date_captured_read_as"] = how
            except ValueError as exc:
                out["errors"].append(f"{where}: {exc}; record rejected")
                out["records_rejected"] += 1
                continue
        seen_ids[identity_key(external_id)] = external_id
        item_annotations: list[ImportedAnnotation] = []
        item: dict[str, object] = {
            "external_id": external_id,
            "text": None,
            "image": file_name,
            "width": width,
            "height": height,
            "metadata": metadata,
            "source": image,
            "annotations": item_annotations,
        }
        items_by_image[external_id] = (item, item_annotations, width, height)
        out["items"].append(item)

    out["annotations_read"] = len(coco_annotations)
    if coco_annotations and not existing_annotator:
        out["errors"].append(
            "COCO annotations carry no annotator name; name who made the "
            "existing annotations at import so the work is attributed — "
            f"all {len(data['annotations'])} annotation record(s) rejected"
        )
        out["annotations_rejected"] += len(coco_annotations)
        return out
    _coco_annotations_into_items(
        out,
        coco_annotations,
        items_by_image,
        categories,
        labels,
        existing_annotator,
    )
    if set_aside:
        out["warnings"].append(
            " and ".join(set_aside)
            + " in the file set aside: the batch stores images, "
            "annotations, and categories only, and a COCO delivery "
            "writes its own info and empty licenses"
        )
    return out
