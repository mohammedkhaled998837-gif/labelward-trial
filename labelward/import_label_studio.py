"""Label Studio JSON / JSON-MIN import (see importers.py for the rules).

Format: https://labelstud.io/guide/export.html and
https://labelstud.io/guide/task_format.html
"""

from collections.abc import Mapping

from . import import_common
from .import_common import (
    ImportResult,
    _conflict_errors,
    _dedupe_annotations,
    _id_text,
    _load_json_import,
    entry_faults,
    id_control_char,
    identity_key,
    read_date,
)
from .import_label_studio_annotations import (
    _label_studio_record_annotations,
)
from .import_label_studio_checks import (
    _KNOWN_ANNOTATION_FIELDS,
    _annotation_task_error,
    _checked_labels,
    _lead_time_error,
    _prediction_rows,
    _project_errors,
    _rectangle_dimension_errors,
    _result_name_errors,
    _result_source_errors,
    _rotation_errors,
    _source_id_errors,
    _span_offset_errors,
    _span_text_errors,
    _task_metadata_errors,
    _timestamp_errors,
)

__all__ = [
    "_KNOWN_ANNOTATION_FIELDS",
    "_annotation_task_error",
    "_checked_labels",
    "_lead_time_error",
    "_prediction_rows",
    "_project_errors",
    "_rectangle_dimension_errors",
    "_result_name_errors",
    "_result_source_errors",
    "_rotation_errors",
    "_source_id_errors",
    "_span_offset_errors",
    "_span_text_errors",
    "_task_metadata_errors",
    "_timestamp_errors",
    "parse_label_studio",
]


def parse_label_studio(
    content: str,
    label_set: list[str] | None,
    task_type: str = "classification",
    text_field: str = "text",
    image_field: str = "image",
    annotator_map: Mapping[str, str] | None = None,
    label_from_name: str | None = None,
    date_field: str | None = None,
    date_order: str = "unambiguous",
) -> ImportResult:
    out, data = _load_json_import(content)
    if data is None:
        return out
    if isinstance(data, dict) and isinstance(data.get("tasks"), list):
        data = data["tasks"]
    elif isinstance(data, dict) and (
        "data" in data or "annotations" in data or "predictions" in data
    ):
        # The task-format documentation example is one task object, not
        # the list an export holds; read it as the one task it is.
        out["warnings"].append(
            "file holds a single task object, not a list of tasks; read as one task"
        )
        data = [data]
    if not isinstance(data, list):
        out["errors"].append(
            "top level is not a list of tasks; Label Studio JSON export is a "
            "list of task objects; nothing was imported"
        )
        return out
    if not data:
        out["errors"].append("file contains an empty task list; nothing was imported")
        return out

    seen_ids: dict[str, str] = {}
    predictions_ignored = 0
    drafts_ignored = 0
    extra_ignored = 0
    for index, record in enumerate(data, start=1):
        where = f"record {index}"
        out["records_read"] += 1
        errors: list[str] = []
        if not isinstance(record, dict):
            out["errors"].append(f"{where}: not a task object; record rejected")
            out["records_rejected"] += 1
            continue
        record_id = record.get("id")
        control = id_control_char(record_id)
        if control is not None:
            out["errors"].append(
                f"{where}: task id contains control character "
                f"U+{ord(control):04X}; remove it in the source file; "
                "record rejected"
            )
            out["records_rejected"] += 1
            continue
        if record_id is None or (isinstance(record_id, str) and not record_id.strip()):
            out["errors"].append(f"{where}: missing task id; record rejected")
            out["records_rejected"] += 1
            continue
        external_id = _id_text(record_id)
        if external_id is None:
            out["errors"].append(
                f"{where}: task id {record_id!r} is not a string or "
                "whole number; record rejected"
            )
            out["records_rejected"] += 1
            continue
        where = f"record {index} (id {external_id})"
        if identity_key(external_id) in seen_ids:
            out["errors"].append(
                f"{where}: duplicate task id {external_id!r} is the same "
                f"task as {seen_ids[identity_key(external_id)]!r} "
                "(identity ignores letter case, format characters, and whitespace "
                "characters); record rejected"
            )
            out["records_rejected"] += 1
            continue

        annotations_raw = record.get("annotations")
        if isinstance(record.get("data"), dict):
            task_data = record["data"]
        elif annotations_raw is None and ("label" in record or "annotator" in record):
            # JSON-MIN: data fields are flattened into the record and the
            # answer sits in "label" with its "annotator" user ID.
            task_data = {
                k: v
                for k, v in record.items()
                if k
                not in (
                    "id",
                    "label",
                    "annotator",
                    "annotation_id",
                    "created_at",
                    "updated_at",
                    "lead_time",
                    "ground_truth",
                    "drafts",
                    "predictions",
                    "project",
                )
            }
            annotations_raw = [
                {
                    "completed_by": record.get("annotator"),
                    "lead_time": record.get("lead_time"),
                    **(
                        {"ground_truth": record["ground_truth"]}
                        if "ground_truth" in record
                        else {}
                    ),
                    "result": [
                        {
                            "type": "choices",
                            "value": {"choices": record.get("label") or []},
                        }
                    ],
                }
            ]
        else:
            out["errors"].append(f"{where}: missing 'data' object; record rejected")
            out["records_rejected"] += 1
            continue

        text = task_data.get(text_field)
        image = task_data.get(image_field)
        # Text/image fields are text. A number or boolean here was
        # str()-coerced unnamed (text 53231 stored '53231', true
        # stored 'True'); refuse naming the field and value so the
        # source file is fixed instead of the task silently changing.
        for field_name, field_value in ((text_field, text), (image_field, image)):
            if field_value is not None and not isinstance(field_value, str):
                errors.append(
                    f"{where}: field {field_name!r} is "
                    f"{field_value!r}, not text; write it as a "
                    "string in the source file"
                )
        if not isinstance(text, str):
            text = None
        if not isinstance(image, str):
            image = None
        if not (text and text.strip()) and not (image and image.strip()):
            errors.append(
                f"{where}: no text in field {text_field!r} and no image in "
                f"field {image_field!r}"
            )
        for field_name, field_value in ((text_field, text), (image_field, image)):
            if not field_value:
                continue
            if len(field_value) > import_common.MAX_FIELD_CHARS:
                errors.append(
                    f"{where}: field {field_name!r} is "
                    f"{len(field_value)} characters; the limit is "
                    f"{import_common.MAX_FIELD_CHARS}; shorten it in the source file"
                )
            if "\x00" in field_value:
                out["warnings"].append(
                    f"{where}: field {field_name!r} contains a NUL "
                    "character (\\x00); it is stored exactly as "
                    "written and will travel into deliveries unless "
                    "the source file is fixed"
                )
        metadata: dict[str, object] = {
            k: v for k, v in task_data.items() if k not in (text_field, image_field)
        }
        _task_metadata_errors(where, metadata, date_field, errors)
        _project_errors(where, record, errors)
        project_value = record.get("project")
        if (isinstance(project_value, int) and not isinstance(project_value, bool)) or (
            isinstance(project_value, str) and project_value.strip(" \t")
        ):
            metadata.setdefault("project", project_value)
        for timestamp in ("created_at", "updated_at"):
            _timestamp_errors(where, record, timestamp, errors)
            timestamp_value = record.get(timestamp)
            if isinstance(timestamp_value, str) and timestamp_value.strip(" \t"):
                metadata.setdefault(timestamp, timestamp_value)
        if date_field and task_data.get(date_field) not in (None, ""):
            try:
                iso, how = read_date(task_data[date_field], date_order)
                metadata[f"{date_field}_iso"] = iso
                metadata[f"{date_field}_read_as"] = how
            except ValueError as exc:
                errors.append(f"{where}: {exc}")
        # Predictions and drafts are lists of objects in a Label
        # Studio export, set aside and counted, never labeler work.
        # A non-list shape, or an entry that is not an object, used
        # to vanish unnamed or be counted as a set-aside prediction
        # or draft nobody wrote; refuse it by name, as with a
        # non-list annotations. Counted here, added to the totals
        # only if the record imports (below), so nothing is
        # reported set aside from a record that was rejected.
        predictions_here = 0
        prediction_rows: list[dict[str, object]] = []
        drafts_here = 0
        for field, noun in (("predictions", "prediction"), ("drafts", "draft")):
            entries = record.get(field)
            faults = entry_faults(entries)
            for fault in faults:
                if fault["reason"] == "not_list":
                    errors.append(f"{where}: {field} is not a list of {noun} objects")
                else:
                    errors.append(
                        f"{where}: {field} entry {fault['index']} "
                        f"{fault['entry']!r} is not "
                        f"a {noun} object; write the {noun} object in the "
                        "source file or leave it out"
                    )
            if faults or not isinstance(entries, list):
                continue
            if field == "predictions":
                predictions_here = len(entries)
                prediction_rows = _prediction_rows(where, entries, errors)
            else:
                drafts_here = len(entries)
        annotations, read_here, cancelled_here, extra_here = (
            _label_studio_record_annotations(
                out,
                where,
                external_id,
                annotations_raw,
                errors,
                label_set,
                annotator_map,
                label_from_name,
            )
        )
        annotations = _dedupe_annotations(out, where, annotations)
        errors.extend(_conflict_errors(where, annotations, task_type))
        out["annotations_read"] += read_here
        if errors:
            out["errors"].extend(e + "; record rejected" for e in errors)
            out["records_rejected"] += 1
            out["annotations_cancelled"] += cancelled_here
            out["annotations_rejected"] += read_here - cancelled_here
            continue
        seen_ids[identity_key(external_id)] = external_id
        predictions_ignored += predictions_here
        drafts_ignored += drafts_here
        extra_ignored += extra_here
        imported_here = sum(1 for a in annotations if not a["cancelled"])
        cancelled_kept = sum(1 for a in annotations if a["cancelled"])
        out["annotations_imported"] += imported_here
        out["annotations_cancelled"] += cancelled_kept
        # Duplicates kept once are the only read entries not imported
        # or cancelled on an accepted record; they count as rejected.
        out["annotations_rejected"] += read_here - imported_here - cancelled_kept
        width: object = None
        height: object = None
        for ann in annotations:
            if ann["extra"].get("original_width"):
                width = ann["extra"]["original_width"]
                height = ann["extra"]["original_height"]
        out["items"].append(
            {
                "external_id": external_id,
                "text": text,
                "image": image,
                "width": width,
                "height": height,
                "metadata": metadata,
                "source": record,
                "annotations": annotations,
                "predictions": prediction_rows,
            }
        )
    if predictions_ignored:
        out["warnings"].append(
            f"{predictions_ignored} model prediction(s) in the file were set "
            "aside; predictions are not labeler work, and their "
            "confidence is stored for the uncertainty queue"
        )
    if extra_ignored:
        out["warnings"].append(
            f"{extra_ignored} annotation(s) carried extra fields that "
            "were set aside; the batch stores the annotation fields "
            "it names only, so a delivery writes none of the extras"
        )
    if drafts_ignored:
        out["warnings"].append(
            f"{drafts_ignored} draft(s) in the file were set aside; "
            "drafts are unfinished work, not labeler labels"
        )
    return out
