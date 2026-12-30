"""Annotation conversion for one Label Studio task record."""

from collections.abc import Mapping

from .import_common import (
    ImportedAnnotation,
    ImportResult,
    _label_list,
    _resolve_annotator,
    _validate_annotation,
    extra_fields_fault,
    field_fault,
    required,
)
from .import_label_studio_checks import (
    _KNOWN_ANNOTATION_FIELDS,
    _annotation_task_error,
    _checked_labels,
    _lead_time_error,
    _rectangle_dimension_errors,
    _result_name_errors,
    _result_source_errors,
    _rotation_errors,
    _source_id_errors,
    _span_offset_errors,
    _span_text_errors,
    _timestamp_errors,
)


def _label_studio_record_annotations(
    out: ImportResult,
    where: str,
    external_id: str,
    annotations_raw: list[object] | None,
    errors: list[str],
    label_set: list[str] | None,
    annotator_map: Mapping[str, str] | None,
    label_from_name: str | None,
) -> tuple[list[ImportedAnnotation], int, int, int]:
    """Convert one record's annotations; counts read/cancelled/extra."""
    annotations: list[ImportedAnnotation] = []
    cancelled_here = 0
    extra_here = 0
    # Annotation counts are label entries: one annotation object can
    # hold several labels, and every entry read lands in exactly one
    # bucket, so read == imported + rejected + cancelled always.
    read_here = 0
    if annotations_raw is not None and not isinstance(annotations_raw, list):
        errors.append(f"{where}: annotations is not a list of annotation objects")
        annotations_raw = []
    for ann_index, ann in enumerate(annotations_raw or [], start=1):
        awhere = f"{where}, annotation {ann_index}"
        if not isinstance(ann, dict):
            read_here += 1
            errors.append(f"{awhere}: not an object")
            continue
        task_error = _annotation_task_error(awhere, ann, external_id)
        if task_error is not None:
            read_here += 1
            errors.append(task_error)
            continue
        # Extra annotation fields by the shared field rule:
        # a control character in an extra field name or
        # string value refuses the annotation naming the
        # field path and code; clean non-null extras are set
        # aside and counted in one summary warning, added to
        # the total only if the record imports.
        extra_fault, has_extra = extra_fields_fault(ann, _KNOWN_ANNOTATION_FIELDS)
        if extra_fault is not None:
            path, control, is_name = extra_fault
            read_here += 1
            if is_name:
                errors.append(
                    f"{awhere}: extra field name contains control "
                    f"character U+{ord(control):04X}; remove it in "
                    "the source file"
                )
            else:
                errors.append(
                    f"{awhere}: extra field {path} contains control "
                    f"character U+{ord(control):04X}; remove it in "
                    "the source file"
                )
            continue
        if has_extra:
            extra_here += 1
        if (
            "ground_truth" in ann
            and field_fault(ann["ground_truth"], "boolean") is not None
        ):
            # ground_truth is a JSON boolean in a Label Studio
            # export. Any other shape is refused by name, never
            # guessed into reference or labeler work.
            read_here += 1
            errors.append(
                f"{awhere}: ground_truth "
                f"{ann['ground_truth']!r} is not true or false; "
                "write the JSON boolean, not a string or number"
            )
            continue
        if ann.get("ground_truth"):
            # A reference answer is not labeler work: set it
            # aside named, before its creator needs a labeler
            # name, so it never enters agreement or quality
            # counts. The task and its ordinary annotations
            # import as before.
            read_here += 1
            out["warnings"].append(
                f"{awhere}: ground_truth annotation set aside; "
                "a reference answer is never counted as a label"
            )
            continue
        annotator, error = _resolve_annotator(
            awhere,
            ann.get("completed_by"),
            annotator_map,
            ann.get("completed_by_name"),
        )
        if error:
            read_here += 1
            errors.append(error)
            continue
        # _resolve_annotator returns a name exactly when it
        # returns no error.
        annotator = required(annotator, "resolved annotator name")
        lead_time_error = _lead_time_error(awhere, ann)
        if lead_time_error is not None:
            results_raw = ann.get("result")
            read_here += (
                max(len(results_raw), 1) if isinstance(results_raw, list) else 1
            )
            errors.append(lead_time_error)
            continue
        timestamp_errors: list[str] = []
        for timestamp in ("created_at", "updated_at"):
            _timestamp_errors(awhere, ann, timestamp, timestamp_errors)
        if timestamp_errors:
            results_raw = ann.get("result")
            read_here += (
                max(len(results_raw), 1) if isinstance(results_raw, list) else 1
            )
            errors.extend(timestamp_errors)
            continue
        if (
            "was_cancelled" in ann
            and field_fault(ann["was_cancelled"], "boolean") is not None
        ):
            # was_cancelled is a JSON boolean in a Label Studio
            # export. The string "false" is truthy in Python and
            # used to count as cancelled, losing the label; any
            # non-boolean is refused by name, never guessed.
            read_here += 1
            errors.append(
                f"{awhere}: was_cancelled "
                f"{ann['was_cancelled']!r} is not true or false; "
                "write the JSON boolean, not a string or number"
            )
            continue
        if ann.get("was_cancelled"):
            read_here += 1
            cancelled_here += 1
            out["warnings"].append(
                f"{awhere}: cancelled annotation by {annotator} recorded "
                "as cancelled and never counted as a label"
            )
            annotations.append(
                {
                    "annotator": annotator,
                    "label": None,
                    "bbox": None,
                    "coord": None,
                    "cancelled": True,
                    "extra": {
                        "lead_time": ann.get("lead_time"),
                        "annotation_created_at": ann.get("created_at"),
                        "annotation_updated_at": ann.get("updated_at"),
                    },
                }
            )
            continue
        results = ann.get("result")
        if not isinstance(results, list) or not results:
            read_here += 1
            errors.append(f"{awhere}: annotation has no result entries")
            continue
        if "result_count" in ann and ann.get("result_count") != len(results):
            out["warnings"].append(
                f"{awhere}: result_count says "
                f"{ann.get('result_count')!r} but the actual result "
                f"list holds {len(results)}; the actual results "
                "were counted, result_count was not trusted"
            )
        ann_id_checked = False
        for result in results:
            if not isinstance(result, dict):
                read_here += 1
                errors.append(f"{awhere}: result entry is not an object")
                continue
            errors_before = len(errors)
            _result_name_errors(awhere, result, errors)
            if len(errors) > errors_before:
                read_here += 1
                continue
            if label_from_name and result.get("from_name") != label_from_name:
                out["warnings"].append(
                    f"{awhere}: result from {result.get('from_name')!r} "
                    f"set aside; the label comes from {label_from_name!r}"
                )
                continue
            _source_id_errors(
                awhere,
                ann if not ann_id_checked else {},
                result,
                errors,
            )
            ann_id_checked = True
            _result_source_errors(awhere, result, errors)
            rtype = result.get("type")
            raw_value = result.get("value")
            value: dict[str, object] = raw_value if isinstance(raw_value, dict) else {}
            _rotation_errors(awhere, value, errors)
            base_extra = {
                "source_annotation_id": ann.get("id"),
                "source_result_id": result.get("id"),
                "source": result.get("source"),
                "rotation": value.get("rotation"),
                "lead_time": ann.get("lead_time"),
                "annotation_created_at": ann.get("created_at"),
                "annotation_updated_at": ann.get("updated_at"),
            }
            if rtype == "choices":
                choices, read_count = _label_list(
                    awhere, "choices", value.get("choices"), errors
                )
                choices = _checked_labels(awhere, "choices", choices, errors)
                read_here += max(read_count, 1)
                if not choices and not read_count:
                    errors.append(
                        f"{awhere}: choices is empty and the annotation "
                        "was not cancelled; no label was chosen"
                    )
                for choice in choices:
                    checked, error = _validate_annotation(
                        awhere,
                        annotator,
                        choice,
                        label_set,
                        None,
                        None,
                        extra=dict(base_extra),
                    )
                    if error:
                        errors.append(error)
                    else:
                        annotations.append(
                            required(checked, "checked choices annotation")
                        )
            elif rtype == "rectanglelabels":
                labels, read_count = _label_list(
                    awhere, "rectanglelabels", value.get("rectanglelabels"), errors
                )
                labels = _checked_labels(awhere, "rectanglelabels", labels, errors)
                _rectangle_dimension_errors(awhere, result, value, errors)
                read_here += max(read_count, 1)
                bbox = [
                    value.get("x"),
                    value.get("y"),
                    value.get("width"),
                    value.get("height"),
                ]
                if not labels and not read_count:
                    errors.append(f"{awhere}: rectanglelabels result with no label")
                for label in labels:
                    checked, error = _validate_annotation(
                        awhere,
                        annotator,
                        label,
                        label_set,
                        bbox,
                        "percent",
                        extra={
                            **base_extra,
                            "original_width": result.get("original_width"),
                            "original_height": result.get("original_height"),
                        },
                    )
                    if error:
                        errors.append(error)
                    else:
                        annotations.append(
                            required(checked, "checked rectangle annotation")
                        )
            elif rtype == "labels":
                labels, read_count = _label_list(
                    awhere, "labels", value.get("labels"), errors
                )
                labels = _checked_labels(awhere, "labels", labels, errors)
                _span_offset_errors(awhere, value, errors)
                _span_text_errors(awhere, value, errors)
                read_here += max(read_count, 1)
                if not labels and not read_count:
                    errors.append(f"{awhere}: labels result with no label")
                for label in labels:
                    checked, error = _validate_annotation(
                        awhere,
                        annotator,
                        label,
                        label_set,
                        None,
                        None,
                        extra={
                            **base_extra,
                            "start": value.get("start"),
                            "end": value.get("end"),
                            "span_text": value.get("text"),
                        },
                    )
                    if error:
                        errors.append(error)
                    else:
                        annotations.append(required(checked, "checked span annotation"))
            else:
                read_here += 1
                errors.append(
                    f"{awhere}: result type {rtype!r} is not choices, "
                    "rectanglelabels, or labels"
                )
    return annotations, read_here, cancelled_here, extra_here
