"""Field-by-field checks for Label Studio task records."""

from collections.abc import Mapping

from .import_common import (
    _id_text,
    canonical_name,
    field_fault,
    id_control_char,
    identity_key,
    nested_control_fault,
    required,
)


def _prediction_rows(
    where: str, entries: list[object], errors: list[str]
) -> list[dict[str, object]]:
    """Model predictions as stored apart from labeler work.

    The score is the model's confidence: absent or null stays
    absent (counted no-score, never guessed), a present score
    that is not a finite number in [0, 1] rejects the record
    naming the value. The predicted label is the first choice /
    rectangle / span label in the result, canonical like a
    labeler label; a prediction with no readable label keeps an
    empty label rather than inventing one.
    """
    rows: list[dict[str, object]] = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            continue
        score = entry.get("score")
        confidence: str | None = None
        if score is not None:
            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or score != score
                or score in (float("inf"), float("-inf"))
                or not 0 <= score <= 1
            ):
                errors.append(
                    f"{where}: prediction {index} score {score!r} is "
                    "not a confidence between 0 and 1; fix it in "
                    "the source file"
                )
                continue
            confidence = repr(float(score))
        label = ""
        result = entry.get("result")
        if isinstance(result, list):
            for part in result:
                if not isinstance(part, dict):
                    continue
                value = part.get("value")
                if not isinstance(value, dict):
                    continue
                for key in ("choices", "rectanglelabels", "labels"):
                    choices = value.get(key)
                    if (
                        isinstance(choices, list)
                        and choices
                        and isinstance(choices[0], str)
                    ):
                        # Only a written label reads as a label: a
                        # number or boolean first choice is no
                        # readable label, never str()-coerced into
                        # '123'/'True' the file never chose.
                        label = canonical_name(choices[0])
                        break
                if label:
                    break
        model = entry.get("model_version")
        rows.append(
            {
                "model_version": canonical_name(model)
                if isinstance(model, str)
                else "",
                "predicted_label": label,
                "confidence": confidence,
            }
        )
    return rows


def _checked_labels(
    where: str, field: str, labels: list[str], errors: list[str]
) -> list[str]:
    """Label entries read by the shared field rule, before identity
    matching: a control character or a blank choice is refused
    naming the record, the field, and the U+XXXX code; clean,
    look-alike, and space/tab-padded labels pass as before."""
    kept: list[str] = []
    for label in labels:
        fault = field_fault(label, "text")
        if fault is None:
            kept.append(label)
        elif fault["reason"] == "control":
            char = required(fault["char"], "control character in a label fault")
            errors.append(
                f"{where}: {field} label carries control character "
                f"U+{ord(char):04X}; fix it in the source file"
            )
        else:
            errors.append(
                f"{where}: {field} label is blank; write the label in the source file"
            )
    return kept


def _span_offset_errors(
    where: str, value: Mapping[str, object], errors: list[str]
) -> None:
    """Span offsets by the shared field rule: present start/end
    must be whole numbers with 0 <= start <= end, refused naming
    the annotation, the field, and the value; absent stays absent."""
    start = value.get("start")
    end = value.get("end")
    for field, offset in (("start", start), ("end", end)):
        fault = field_fault(offset, "whole", minimum=0)
        if fault is None:
            continue
        if fault["reason"] == "below":
            errors.append(
                f"{where}: span {field} {offset} is negative; offsets count from 0"
            )
        else:
            errors.append(
                f"{where}: span {field} {offset!r} is not a whole "
                "number; write it as a JSON integer in the source file"
            )
    if (
        isinstance(start, int)
        and not isinstance(start, bool)
        and isinstance(end, int)
        and not isinstance(end, bool)
        and start >= 0
        and end >= 0
        and end < start
    ):
        errors.append(f"{where}: span end {end} is before start {start}")


def _span_text_errors(
    where: str, value: Mapping[str, object], errors: list[str]
) -> None:
    """Span text by the shared field rule: present text must be
    text without control characters (tab/CR/LF excepted: span
    text quotes task text); absent stays absent."""
    text = value.get("text")
    fault = field_fault(text, "text", blank_ok=True, newlines=True)
    if fault is None:
        return
    if fault["reason"] == "not_text":
        errors.append(
            f"{where}: span text {text!r} is not text; "
            "write it as a string in the source file"
        )
    else:
        char = required(fault["char"], "control character in a span text fault")
        errors.append(
            f"{where}: span text contains control character "
            f"U+{ord(char):04X}; remove it in the source file"
        )


def _result_source_errors(
    where: str, result: Mapping[str, object], errors: list[str]
) -> None:
    """Result source by the shared field rule: present source
    must be non-blank text without control characters (except
    tab); absent stays absent."""
    source = result.get("source")
    fault = field_fault(source, "text")
    if fault is None:
        return
    if fault["reason"] == "not_text":
        errors.append(
            f"{where}: result source {source!r} is not text; "
            "write it as a string in the source file"
        )
    elif fault["reason"] == "control":
        char = required(fault["char"], "control character in a source fault")
        errors.append(
            f"{where}: result source contains control character "
            f"U+{ord(char):04X}; remove it in the source file"
        )
    else:
        errors.append(
            f"{where}: result source is blank; "
            "write the source in the source file or leave it out"
        )


def _lead_time_error(where: str, ann: Mapping[str, object]) -> str | None:
    """Annotation lead_time by the shared field rule: present
    must be a finite number of seconds not below 0; absent and
    null stay absent."""
    lead_time = ann.get("lead_time")
    if field_fault(lead_time, "number", minimum=0) is None:
        return None
    return (
        f"{where}: lead_time {lead_time!r} is not a number of "
        "seconds not below 0; write the seconds in the source "
        "file or leave it out"
    )


def _annotation_task_error(
    where: str, ann: Mapping[str, object], external_id: str
) -> str | None:
    """Annotation task link read as written, before it is counted.

    Each annotation in a Label Studio export names the task it
    belongs to. The link used to go unread, so an annotation
    naming a different task was counted on the enclosing record
    in silence — agreement and quality credit on the wrong task —
    and a link that is not an id at all was not even read. A
    present link must be a usable id naming the enclosing record
    under the same identity reading as task ids; absent and null
    stay absent.
    """
    link = ann.get("task")
    if link is None:
        return None
    control = id_control_char(link)
    if control is not None:
        return (
            f"{where}: annotation task link carries control "
            f"character U+{ord(control):04X}; remove it in the "
            "source file"
        )
    link_text = _id_text(link)
    if link_text is None or not link_text.strip():
        return (
            f"{where}: annotation task link {link!r} is not a "
            "string or whole number naming its task; write the "
            "task id in the source file or leave it out"
        )
    if identity_key(link_text) != identity_key(external_id):
        return (
            f"{where}: annotation task link {link!r} names a "
            f"different task than record id {external_id!r}; an "
            "annotation is never counted on a task it does not name"
        )
    return None


def _result_name_errors(
    where: str, result: Mapping[str, object], errors: list[str]
) -> None:
    """Result from_name/to_name by the shared field rule: a
    present name must be non-blank text without control
    characters (except tab); absent stays absent and a clean
    other from_name is still set aside as before."""
    for field in ("from_name", "to_name"):
        name = result.get(field)
        fault = field_fault(name, "text")
        if fault is None:
            continue
        if fault["reason"] == "not_text":
            errors.append(
                f"{where}: {field} {name!r} is not text; "
                "write it as a string in the source file"
            )
        elif fault["reason"] == "control":
            char = required(fault["char"], "control character in a name fault")
            errors.append(
                f"{where}: {field} contains control character "
                f"U+{ord(char):04X}; remove it in the source file"
            )
        else:
            errors.append(
                f"{where}: {field} is blank; "
                "write the name in the source file or leave it out"
            )


def _rectangle_dimension_errors(
    where: str,
    result: Mapping[str, object],
    value: Mapping[str, object],
    errors: list[str],
) -> None:
    """Rectangle dimensions by the shared field rule: present
    original_width/original_height must come as a pair of finite
    numbers above 0; a one-sided dimension is refused naming
    the missing field, and absent values stay absent."""
    for field in ("original_width", "original_height"):
        dimension = result.get(field)
        fault = field_fault(dimension, "number", minimum=0, exclusive_minimum=True)
        if fault is None:
            continue
        if fault["reason"] == "below":
            errors.append(
                f"{where}: {field} {dimension!r} is not above 0; "
                "an image dimension counts up from 0"
            )
        else:
            errors.append(
                f"{where}: {field} {dimension!r} is not a finite "
                "number; write it as a JSON number in the source file"
            )
    width = result.get("original_width")
    height = result.get("original_height")
    if (width is None) != (height is None):
        missing = "original_height" if height is None else "original_width"
        present = "original_width" if height is None else "original_height"
        errors.append(
            f"{where}: {missing} is missing beside {present}; "
            "write both image dimensions in the source file"
        )


def _rotation_errors(
    where: str, value: Mapping[str, object], errors: list[str]
) -> None:
    """Rotation by the shared field rule on every result type:
    present must be a finite number; absent stays absent."""
    rotation = value.get("rotation")
    if field_fault(rotation, "number") is not None:
        errors.append(
            f"{where}: rotation {rotation!r} is not a finite "
            "number; write it as a JSON number in the source file"
        )


def _source_id_errors(
    where: str,
    ann: Mapping[str, object],
    result: Mapping[str, object],
    errors: list[str],
) -> None:
    """Source annotation/result ids by the shared field rule: a
    present id must be a whole number or non-blank text without
    control characters (except tab); absent stays absent."""
    for field, source_id in (
        ("annotation id", ann.get("id")),
        ("result id", result.get("id")),
    ):
        fault = field_fault(source_id, "id")
        if fault is None:
            continue
        if fault["reason"] == "control":
            char = required(fault["char"], "control character in an id fault")
            errors.append(
                f"{where}: {field} carries control character "
                f"U+{ord(char):04X}; fix it in the source file"
            )
        elif fault["reason"] == "blank":
            errors.append(f"{where}: {field} is blank; write the id in the source file")
        else:
            errors.append(
                f"{where}: {field} {source_id!r} is not text or a whole "
                "number; write it as a string or JSON integer in the "
                "source file"
            )


def _timestamp_errors(
    where: str, record: Mapping[str, object], field: str, errors: list[str]
) -> None:
    """created_at/updated_at by the shared field rule, task and
    annotation alike: present must be non-blank text without
    control characters (except tab); no date format is invented,
    the text is carried exactly. Absent (or null) stays absent."""
    value = record.get(field)
    fault = field_fault(value, "text")
    if fault is None:
        return
    if fault["reason"] == "not_text":
        errors.append(
            f"{where}: {field} {value!r} is not text; "
            "write it as a string in the source file"
        )
    elif fault["reason"] == "control":
        char = required(fault["char"], "control character in a field fault")
        errors.append(
            f"{where}: {field} carries control character "
            f"U+{ord(char):04X}; fix it in the source file"
        )
    else:
        errors.append(f"{where}: {field} is blank; write it in the source file")


def _project_errors(
    where: str, record: Mapping[str, object], errors: list[str]
) -> None:
    """Task project by the shared field rule: present must be a
    whole number or non-blank text without control characters
    (except tab); absent (or null) stays absent and a clean
    value is carried exactly into the item metadata."""
    value = record.get("project")
    fault = field_fault(value, "id")
    if fault is None:
        return
    if fault["reason"] == "control":
        char = required(fault["char"], "control character in a project fault")
        errors.append(
            f"{where}: project carries control character "
            f"U+{ord(char):04X}; fix it in the source file"
        )
    elif fault["reason"] == "blank":
        errors.append(f"{where}: project is blank; write it in the source file")
    else:
        errors.append(
            f"{where}: project {value!r} is not text or a whole "
            "number; write it as a string or JSON integer in the "
            "source file"
        )


_KNOWN_ANNOTATION_FIELDS = frozenset(
    {
        "id",
        "completed_by",
        "completed_by_name",
        "result",
        "was_cancelled",
        "ground_truth",
        "created_at",
        "updated_at",
        "lead_time",
        "result_count",
        "task",
    }
)


def _task_metadata_errors(
    where: str,
    metadata: Mapping[str, object],
    date_field: str | None,
    errors: list[str],
) -> None:
    """Task metadata by the shared field rule: a control
    character except tab/CR/LF in a field name or a string value
    (top-level or nested) refuses the record naming the field
    and its U+XXXX code; clean values keep their exact JSON
    shape. The chosen date field is read by read_date, which
    already refuses a control character by name."""
    for field, value in metadata.items():
        if field == date_field:
            continue
        fault = nested_control_fault(field, {field: value})
        if fault is None:
            continue
        _path, control, is_name = fault
        if is_name:
            errors.append(
                f"{where}: metadata field name carries control character "
                f"U+{ord(control):04X}; fix it in the source file"
            )
        else:
            errors.append(
                f"{where}: metadata field {field!r} carries control "
                f"character U+{ord(control):04X}; fix it in the source file"
            )
