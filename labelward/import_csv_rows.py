"""Row-level CSV import helpers (see import_csv.py)."""

from collections.abc import Mapping
from typing import NamedTuple

from .import_common import (
    ImportedAnnotation,
    ImportResult,
    _validate_annotation,
    canonical_name,
    field_fault,
    identity_key,
    read_date,
    required,
)


class _CsvContext(NamedTuple):
    cols: dict[str, str]
    header: list[str]
    label_set: list[str] | None
    existing_annotator: str | None
    annotator_map: Mapping[str, str] | None
    date_order: str


def _reject_record(out: ImportResult, label_present: bool) -> None:
    out["records_rejected"] += 1
    if label_present:
        out["annotations_rejected"] += 1


def _clean_row(row: dict[str | None, str | list[str] | None]) -> dict[str, str | None]:
    clean: dict[str, str | None] = {}
    for key, value in row.items():
        # A list value sits only under the None key (extra fields,
        # refused below by count); named columns hold text or None.
        if key is None or isinstance(value, list):
            continue
        clean[key.strip()] = value
    return clean


def _shape_error(
    row: dict[str | None, str | list[str] | None],
    header: list[str],
    where: str,
) -> str | None:
    if None in row and row[None]:
        extra = row[None]
        count = len(extra) if isinstance(extra, list) else 0
        return (
            f"{where}: row has {len(header) + count} fields "
            f"where the header has {len(header)}; record rejected"
        )
    missing = [key for key, value in row.items() if value is None]
    if missing:
        # The mirror of the extra-fields row: a row shorter than
        # the header (a truncated export line) would read its
        # missing trailing columns as absent and import in
        # silence. Written-empty trailing cells are "" and
        # import as before; only unwritten fields are None.
        return (
            f"{where}: row has {len(header) - len(missing)} fields "
            f"where the header has {len(header)}; record rejected"
        )
    return None


def _cell_control_problems(
    clean: dict[str, str | None], cols: dict[str, str], where: str
) -> list[str]:
    # The id, annotator and image cells are read as written: a
    # control character around any of them would
    # strip/canonicalise to a clean id, labeler or image name
    # nobody wrote cleanly, an internal one would be stored
    # invisibly, a control-only annotator cell beside a label
    # would read as absent and credit the annotation to the
    # fallback labeler, and a control-only image cell would
    # read as no image at all.
    cell_problems: list[str] = []
    for column in dict.fromkeys((cols["id"], cols["annotator"], cols["image"])):
        raw_cell = clean.get(column)
        if not raw_cell:
            continue
        fault = field_fault(raw_cell, "text", blank_ok=True)
        cell_control = fault["char"] if fault is not None else None
        if cell_control is not None:
            cell_problems.append(
                f"{where}: {column} cell carries control character "
                f"U+{ord(cell_control):04X}"
            )
    return cell_problems


def _content(
    clean: dict[str, str | None],
    cols: dict[str, str],
    where: str,
    date_order: str,
) -> tuple[str | None, str | None, dict[str, object], list[str]]:
    errors: list[str] = []
    text = clean.get(cols["text"])
    image = clean.get(cols["image"])
    if image is not None:
        image = image.strip(" \t") or None
    if not (text and text.strip()) and not image:
        errors.append(f"{where}: missing text and image")
    # The text cell is read as written like every other mapped
    # cell: a control character other than tab or a line break
    # would be stored invisibly in task text that travels into
    # deliveries. NUL alone keeps its warning above and is
    # stored exactly.
    if text:
        fault = field_fault(text, "text", blank_ok=True, newlines=True, nul=True)
        text_control = fault["char"] if fault is not None else None
        if text_control is not None:
            errors.append(
                f"{where}: {cols['text']} cell carries control "
                f"character U+{ord(text_control):04X}; the text is "
                "read as written"
            )
    mapped = {v for v in cols.values() if v}
    metadata: dict[str, object] = {k: v for k, v in clean.items() if k not in mapped}
    # An unmapped column is copied into the item metadata exactly
    # as written and travels into deliveries, so a control
    # character in such a cell would be stored invisibly in
    # metadata nobody wrote cleanly. Refuse it by name, as with
    # every mapped cell; tab and CR/LF (a quoted multi-line
    # value) are written text and import exactly.
    for column, value in metadata.items():
        if not isinstance(value, str):
            continue
        fault = field_fault(value, "text", blank_ok=True, newlines=True)
        metadata_control = fault["char"] if fault is not None else None
        if metadata_control is not None:
            errors.append(
                f"{where}: {column} cell carries control character "
                f"U+{ord(metadata_control):04X}; the metadata is read as written"
            )
    if cols["date"]:
        raw_date = (clean.get(cols["date"]) or "").strip(" \t")
        metadata[cols["date"]] = clean.get(cols["date"])
        if not raw_date:
            errors.append(
                f"{where}: missing {cols['date']}; an empty required "
                "cell is an error, never filled by a program value"
            )
        else:
            try:
                iso, how = read_date(raw_date, date_order)
                metadata[f"{cols['date']}_iso"] = iso
                metadata[f"{cols['date']}_read_as"] = how
            except ValueError as exc:
                errors.append(f"{where}: {exc}")
    return text, image, metadata, errors


def _label_annotation(
    clean: dict[str, str | None],
    ctx: _CsvContext,
    where: str,
    raw_label_cell: str,
) -> tuple[list[ImportedAnnotation], list[str]]:
    cols = ctx.cols
    errors: list[str] = []
    annotations: list[ImportedAnnotation] = []
    # The label cell is read as written: a control character
    # (except tab) refuses the record naming the label column
    # and its code, instead of being stripped to the clean
    # label or stored invisibly.
    label_fault = field_fault(raw_label_cell, "text", blank_ok=True)
    label_control = label_fault["char"] if label_fault is not None else None
    label = "" if label_control else raw_label_cell.strip()
    if label_control:
        errors.append(
            f"{where}: {cols['label']} contains control character "
            f"U+{ord(label_control):04X}; the label is read as written"
        )
    raw_annotator_cell = (clean.get(cols["annotator"]) or "").strip()
    if raw_annotator_cell and not label and not label_control:
        errors.append(
            f"{where}: labeler {raw_annotator_cell!r} is present but "
            f"{cols['label']} is empty; label and labeler are "
            "either both present or both empty"
        )
    if label:
        raw_annotator = (clean.get(cols["annotator"]) or "").strip()
        if raw_annotator and ctx.annotator_map:
            annotator = ctx.annotator_map.get(raw_annotator)
            if not annotator:
                errors.append(
                    f"{where}: labeler {raw_annotator!r} has no name in "
                    "the mapping given at import"
                )
                annotator = None
        else:
            annotator = raw_annotator or ctx.existing_annotator
        if annotator:
            checked, error = _validate_annotation(
                where, annotator, label, ctx.label_set, None, None
            )
            if error:
                errors.append(error)
            else:
                # _validate_annotation returns a checked annotation
                # exactly when it returns no error.
                annotations.append(required(checked, "checked CSV annotation"))
        elif not raw_annotator:
            errors.append(
                f"{where}: label {label!r} has no labeler; name who "
                "made the existing labels"
            )
    return annotations, errors


def _process_row(
    row: dict[str | None, str | list[str] | None],
    line: int,
    ctx: _CsvContext,
    out: ImportResult,
    seen_ids: dict[str, str],
) -> None:
    cols = ctx.cols
    where = f"line {line}"
    out["records_read"] += 1
    clean = _clean_row(row)
    # A label cell on the row is an annotation read; if the record
    # is rejected for any reason it counts as rejected, so the
    # report row always adds up. Presence is read as written:
    # only space/tab padding is empty, so a control-only label
    # cell counts as read and is refused below by name instead
    # of vanishing.
    raw_label_cell = clean.get(cols["label"]) or ""
    label_present = bool(raw_label_cell.strip(" \t"))
    if label_present:
        out["annotations_read"] += 1
    shape_error = _shape_error(row, ctx.header, where)
    if shape_error is not None:
        out["errors"].append(shape_error)
        _reject_record(out, label_present)
        return
    cell_problems = _cell_control_problems(clean, cols, where)
    if cell_problems:
        out["errors"].extend(e + "; record rejected" for e in cell_problems)
        _reject_record(out, label_present)
        return
    external_id = canonical_name(clean.get(cols["id"]) or "")
    if not external_id:
        out["errors"].append(f"{where}: missing task id; record rejected")
        _reject_record(out, label_present)
        return
    where = f"line {line} (id {external_id})"
    if any(isinstance(v, str) and "\x00" in v for v in clean.values()):
        out["warnings"].append(
            f"{where}: text contains a NUL byte (\\x00); it is "
            "stored exactly as written and will travel into "
            "deliveries unless the source file is fixed"
        )
    if identity_key(external_id) in seen_ids:
        out["errors"].append(
            f"{where}: duplicate task id {external_id!r} is the same "
            f"task as {seen_ids[identity_key(external_id)]!r} "
            "(identity ignores letter case, format characters, and whitespace "
            "characters); record rejected"
        )
        _reject_record(out, label_present)
        return
    text, image, metadata, errors = _content(clean, cols, where, ctx.date_order)
    annotations, label_errors = _label_annotation(clean, ctx, where, raw_label_cell)
    errors.extend(label_errors)
    if errors:
        out["errors"].extend(e + "; record rejected" for e in errors)
        _reject_record(out, label_present)
        return
    seen_ids[identity_key(external_id)] = external_id
    out["annotations_imported"] += len(annotations)
    out["items"].append(
        {
            "external_id": external_id,
            "text": text,
            "image": image,
            "width": None,
            "height": None,
            "metadata": metadata,
            "source": clean,
            "annotations": annotations,
        }
    )
