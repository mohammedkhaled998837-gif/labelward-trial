"""CSV task-list import and the format dispatch (see importers.py).

CSV is the team's own spreadsheet export; column names are confirmed
by the QA lead at import (the mapping is a parameter, never guessed).
"""

import csv
import io
from collections.abc import Mapping

from . import import_common
from .import_coco import parse_coco
from .import_common import (
    ImportedAnnotation,
    ImportResult,
    _result,
    _validate_annotation,
    canonical_name,
    field_fault,
    identity_key,
    read_date,
)
from .import_label_studio import parse_label_studio

DEFAULT_CSV_COLUMNS = {
    "id": "id",
    "text": "text",
    "image": "image",
    "label": "label",
    "annotator": "annotator",
    "date": "",
}


def _detect_delimiter(content: str) -> str | None:
    """Delimiter from the header line: comma, semicolon, or tab.

    Excel in many locales saves CSV with semicolons. The detected
    delimiter is reported back so the lead can see how the file was read.
    """
    for line in content.splitlines():
        if line.strip():
            counts = {d: line.count(d) for d in (",", ";", "\t")}
            best = max(counts, key=lambda d: counts[d])
            return best if counts[best] > 0 else None
    return None


def parse_csv(
    content: str,
    label_set: list[str] | None,
    task_type: str = "classification",
    columns: Mapping[str, str] | None = None,
    existing_annotator: str | None = None,
    annotator_map: Mapping[str, str] | None = None,
    date_order: str = "unambiguous",
    delimiter: str = "auto",
) -> ImportResult:
    out = _result()
    cols: dict[str, str] = {**DEFAULT_CSV_COLUMNS, **(columns or {})}
    if not content.strip():
        out["errors"].append("file is empty; nothing was read")
        return out
    if delimiter == "auto":
        detected = _detect_delimiter(content)
        if detected is None:
            out["errors"].append(
                "no delimiter found in the header line: the file is not "
                "separated by commas, semicolons, or tabs, so the "
                "delimiter is wrong or the file is not CSV; "
                "nothing was imported"
            )
            return out
        delimiter = detected
    elif delimiter not in (",", ";", "\t"):
        out["errors"].append(
            f"delimiter {delimiter!r} is not comma, semicolon, or tab; "
            "nothing was imported"
        )
        return out
    out["delimiter"] = delimiter
    delimiter_name = {",": "comma", ";": "semicolon", "\t": "tab"}[delimiter]
    if csv.field_size_limit() < import_common.CSV_FIELD_LIMIT:
        csv.field_size_limit(import_common.CSV_FIELD_LIMIT)
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), delimiter=delimiter)
    fieldnames = reader.fieldnames
    if not fieldnames:
        out["errors"].append("CSV file has no header row; nothing was read")
        return out
    # Header names are read as typed: a blank name would land every
    # unnamed column under the same empty key, so a second unnamed
    # column silently replaces the first, and a whitespace control
    # character around a name would strip to a column nobody wrote
    # cleanly. Both refuse the whole file by name.
    header_problems: list[str] = []
    for position, raw_name in enumerate(fieldnames, start=1):
        fault = field_fault(raw_name, "text")
        if fault is not None and fault["reason"] == "control":
            control = fault["char"]
            assert control is not None
            header_problems.append(
                f"column {position} carries control character U+{ord(control):04X}"
            )
        elif fault is not None:
            header_problems.append(f"column {position} has a blank header name")
    if header_problems:
        out["errors"].append(
            "header "
            + "; ".join(header_problems)
            + "; name every column in the source file; "
            "nothing was imported"
        )
        return out
    header = [h.strip() for h in fieldnames]
    seen_header: dict[str, str] = {}
    duplicate_header = []
    for name in header:
        if not name:
            continue
        if identity_key(name) in seen_header:
            duplicate_header.append(seen_header[identity_key(name)])
        else:
            seen_header[identity_key(name)] = name
    if duplicate_header:
        # DictReader keeps only the last of a repeated column, so
        # id,id imported the second id and the first vanished
        # unnamed. A repeated header name (after stripping spaces,
        # ignoring case, format characters, and whitespace) is refused.
        names = ", ".join(repr(n) for n in duplicate_header)
        out["errors"].append(
            f"header {header} has duplicate column {names}; the second "
            "column would silently replace the first; rename the "
            "repeated column in the source file; "
            "nothing was imported"
        )
        return out
    if cols["id"] not in header:
        out["errors"].append(
            f"header {header} has no id column {cols['id']!r} when read "
            f"with a {delimiter_name} delimiter; confirm the column names "
            "and the delimiter at import; nothing was imported"
        )
        return out
    if cols["text"] not in header and cols["image"] not in header:
        out["errors"].append(
            f"header {header} has neither the text column {cols['text']!r} "
            f"nor the image column {cols['image']!r}; confirm the column "
            "names at import; nothing was imported"
        )
        return out
    if cols["date"] and cols["date"] not in header:
        out["errors"].append(
            f"header {header} has no date column {cols['date']!r}; "
            "confirm the column names at import; nothing was imported"
        )
        return out

    seen_ids: dict[str, str] = {}
    prev_line = reader.line_num
    while True:
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            out["records_read"] += 1
            out["records_rejected"] += 1
            out["errors"].append(
                f"line {prev_line + 1}: CSV field could not be read "
                f"({exc}); the deliberate field limit is "
                f"{import_common.CSV_FIELD_LIMIT} characters; record rejected, "
                "nothing from this record was imported"
            )
            continue
        line = reader.line_num
        prev_line = line
        if all(v is None or str(v).strip() == "" for v in row.values()):
            continue
        where = f"line {line}"
        out["records_read"] += 1
        errors: list[str] = []
        clean: dict[str, str | None] = {}
        for key, value in row.items():
            # A list value sits only under the None key (extra fields,
            # refused below by count); named columns hold text or None.
            if key is None or isinstance(value, list):
                continue
            clean[key.strip()] = value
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
        if None in row and row[None]:
            out["errors"].append(
                f"{where}: row has {len(header) + len(row[None])} fields "
                f"where the header has {len(header)}; record rejected"
            )
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
        missing = [key for key, value in row.items() if value is None]
        if missing:
            # The mirror of the extra-fields row: a row shorter than
            # the header (a truncated export line) would read its
            # missing trailing columns as absent and import in
            # silence. Written-empty trailing cells are "" and
            # import as before; only unwritten fields are None.
            out["errors"].append(
                f"{where}: row has {len(header) - len(missing)} fields "
                f"where the header has {len(header)}; record rejected"
            )
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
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
            control = fault["char"] if fault is not None else None
            if control is not None:
                cell_problems.append(
                    f"{where}: {column} cell carries control character "
                    f"U+{ord(control):04X}"
                )
        if cell_problems:
            out["errors"].extend(e + "; record rejected" for e in cell_problems)
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
        external_id = canonical_name(clean.get(cols["id"]) or "")
        if not external_id:
            out["errors"].append(f"{where}: missing task id; record rejected")
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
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
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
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
            control = fault["char"] if fault is not None else None
            if control is not None:
                errors.append(
                    f"{where}: {cols['text']} cell carries control "
                    f"character U+{ord(control):04X}; the text is "
                    "read as written"
                )
        mapped = {v for v in cols.values() if v}
        metadata: dict[str, object] = {
            k: v for k, v in clean.items() if k not in mapped
        }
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
            control = fault["char"] if fault is not None else None
            if control is not None:
                errors.append(
                    f"{where}: {column} cell carries control character "
                    f"U+{ord(control):04X}; the metadata is read as written"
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
            if raw_annotator and annotator_map:
                annotator = annotator_map.get(raw_annotator)
                if not annotator:
                    errors.append(
                        f"{where}: labeler {raw_annotator!r} has no name in "
                        "the mapping given at import"
                    )
                    annotator = None
            else:
                annotator = raw_annotator or existing_annotator
            if annotator:
                checked, error = _validate_annotation(
                    where, annotator, label, label_set, None, None
                )
                if error:
                    errors.append(error)
                else:
                    # _validate_annotation returns a checked annotation
                    # exactly when it returns no error.
                    assert checked is not None
                    annotations.append(checked)
            elif not raw_annotator:
                errors.append(
                    f"{where}: label {label!r} has no labeler; name who "
                    "made the existing labels"
                )
        if errors:
            out["errors"].extend(e + "; record rejected" for e in errors)
            out["records_rejected"] += 1
            if label_present:
                out["annotations_rejected"] += 1
            continue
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
    if out["records_read"] == 0 and not out["errors"]:
        out["errors"].append(
            "CSV file has a header but no task rows; nothing was imported"
        )
    return out


def parse_import(
    fmt: str,
    content: str,
    label_set: list[str] | None = None,
    task_type: str = "classification",
    text_field: str = "text",
    image_field: str = "image",
    columns: Mapping[str, str] | None = None,
    existing_annotator: str | None = None,
    annotator_map: Mapping[str, str] | None = None,
    label_from_name: str | None = None,
    date_field: str | None = None,
    date_order: str = "unambiguous",
    delimiter: str = "auto",
) -> ImportResult:
    if fmt == "label_studio":
        return parse_label_studio(
            content,
            label_set,
            task_type,
            text_field,
            image_field,
            annotator_map,
            label_from_name,
            date_field,
            date_order,
        )
    if fmt == "coco":
        return parse_coco(content, label_set, task_type, existing_annotator, date_order)
    if fmt == "csv":
        return parse_csv(
            content,
            label_set,
            task_type,
            columns,
            existing_annotator,
            annotator_map,
            date_order,
            delimiter,
        )
    raise ValueError(f"unknown import format {fmt!r}")
