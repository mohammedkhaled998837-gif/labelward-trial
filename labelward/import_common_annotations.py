"""Annotation checks shared by the import format parsers."""

from collections.abc import Iterable, Mapping

from .import_common_fields import field_fault, required
from .import_common_reading import _is_number, _resolve_label, canonical_name
from .import_common_types import ImportedAnnotation, ImportResult

# --------------------------------------------------------------- annotations


def _validate_annotation(
    where: str,
    annotator: str,
    label: object,
    label_set: Iterable[str] | None,
    bbox: object,
    coord: str | None,
    extra: dict[str, object] | None = None,
    image_width: float | None = None,
    image_height: float | None = None,
) -> tuple[ImportedAnnotation | None, str | None]:
    """Return (annotation, None) or (None, error_message)."""
    if label_set is not None:
        resolved = _resolve_label(label, label_set)
        if resolved is None:
            return None, (f"{where}: label {label!r} is not in the batch label set")
        label = resolved
    else:
        label = canonical_name(label)
    box: list[float] | None = None
    if bbox is not None:
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            return None, (
                f"{where}: malformed box {bbox!r} "
                "(need [x, y, width, height] as four finite numbers)"
            )
        numbers: list[float] = []
        for entry in bbox:
            if not _is_number(entry) or not isinstance(entry, (int, float)):
                return None, (
                    f"{where}: malformed box {bbox!r} "
                    "(need [x, y, width, height] as four finite numbers)"
                )
            numbers.append(float(entry))
        x, y, width, height = numbers
        if width <= 0 or height <= 0 or x < 0 or y < 0:
            return None, (
                f"{where}: malformed box {bbox!r} "
                "(x and y at least 0, width and height above 0)"
            )
        if coord == "percent" and (x + width > 100 or y + height > 100):
            return None, (
                f"{where}: box {bbox!r} runs past the image edge "
                "(Label Studio boxes are percentages of the image size)"
            )
        if coord == "pixels":
            if image_width is not None and x + width > image_width:
                return None, (
                    f"{where}: box {bbox!r} runs past the image edge "
                    f"(x + width = {x + width:g} > image width {image_width:g})"
                )
            if image_height is not None and y + height > image_height:
                return None, (
                    f"{where}: box {bbox!r} runs past the image edge "
                    f"(y + height = {y + height:g} > image height {image_height:g})"
                )
        box = [x, y, width, height]
    return {
        "annotator": annotator,
        "label": label,
        "bbox": box,
        "coord": coord if box is not None else None,
        "cancelled": False,
        "extra": extra or {},
    }, None


def _span_offsets(ann: ImportedAnnotation) -> tuple[int, int] | None:
    """A span annotation's offsets, or None for a plain label answer."""
    extra = ann.get("extra") or {}
    start, end = extra.get("start"), extra.get("end")
    if (
        isinstance(start, int)
        and not isinstance(start, bool)
        and isinstance(end, int)
        and not isinstance(end, bool)
    ):
        return (start, end)
    return None


def _dedupe_annotations(
    out: ImportResult, where: str, annotations: list[ImportedAnnotation]
) -> list[ImportedAnnotation]:
    seen: set[
        tuple[str, str | None, tuple[float, ...] | None, bool, tuple[int, int] | None]
    ] = set()
    kept: list[ImportedAnnotation] = []
    for ann in annotations:
        key = (
            ann["annotator"],
            ann["label"],
            tuple(ann["bbox"]) if ann["bbox"] else None,
            ann["cancelled"],
            _span_offsets(ann),
        )
        if key in seen:
            out["warnings"].append(
                f"{where}: duplicate annotation by {ann['annotator']} "
                f"({ann['label']!r}) kept once"
            )
            continue
        seen.add(key)
        kept.append(ann)
    return kept


def _conflict_errors(
    where: str, annotations: Iterable[ImportedAnnotation], task_type: str
) -> list[str]:
    if task_type != "classification":
        return []
    by_annotator: dict[str, set[str]] = {}
    for ann in annotations:
        label = ann["label"]
        # Span answers are sets of spans: several spans, even with
        # different labels, are one answer, not conflicting labels.
        if not ann["cancelled"] and label is not None and _span_offsets(ann) is None:
            by_annotator.setdefault(ann["annotator"], set()).add(label)
    errors = []
    for annotator in sorted(by_annotator):
        labels = by_annotator[annotator]
        if len(labels) > 1:
            errors.append(
                f"{where}: {annotator} gave conflicting labels "
                f"{sorted(labels)} on a classification task"
            )
    return errors


def _resolve_annotator(
    where: str,
    completed_by: object,
    annotator_map: Mapping[str, str] | None,
    completed_by_name: object = None,
) -> tuple[str | None, str | None]:
    """Label Studio completed_by is a user ID number; the lead names it.

    Returns (name, None) or (None, error). A name that arrives inside the
    file itself (completed_by_name, as Labelward's own export writes) is
    used as given; an ID with no name from the lead is an error, never an
    invented name. Either name is read as written: a control character
    (except tab) or a blank name is refused by record, because the store
    matches labelers by exact name and such a spelling would become a
    second, invisible labeler beside the clean name, splitting
    agreement. Space/tab padding is not identity and reads clean.
    """

    def checked(name: str, field: str) -> tuple[str | None, str | None]:
        fault = field_fault(name, "text")
        if fault is not None and fault["reason"] == "control":
            char = required(fault["char"], "control character in a name fault")
            return None, (
                f"{where}: {field} contains control character "
                f"U+{ord(char):04X}; fix the name in the source "
                "file so this annotation is not recorded under a "
                "second, invisible labeler"
            )
        clean = canonical_name(name)
        if not clean:
            return None, (
                f"{where}: {field} is blank; write the labeler name "
                "as text so this annotation is not recorded under "
                "an invisible labeler"
            )
        return clean, None

    if completed_by_name:
        if not isinstance(completed_by_name, str):
            return None, (
                f"{where}: completed_by_name {completed_by_name!r} "
                "is not a name; write the labeler name as text"
            )
        return checked(completed_by_name, "completed_by_name")
    if completed_by is None:
        return None, f"{where}: annotation is missing completed_by"
    if isinstance(completed_by, bool) or not isinstance(completed_by, int):
        return None, (f"{where}: completed_by {completed_by!r} is not a user ID number")
    name = (annotator_map or {}).get(str(completed_by))
    if not name:
        return None, (
            f"{where}: completed_by {completed_by} has no name; "
            "name each labeler ID at import"
        )
    return checked(name, f"the name given for completed_by {completed_by}")
