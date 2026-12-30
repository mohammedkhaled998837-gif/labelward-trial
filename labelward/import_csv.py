"""CSV task-list import and the format dispatch (see importers.py).

CSV is the team's own spreadsheet export; column names are confirmed
by the QA lead at import (the mapping is a parameter, never guessed).
"""

import csv
import io
from collections.abc import Mapping, Sequence

from . import import_common
from .import_coco import parse_coco
from .import_common import (
    ImportResult,
    _result,
    field_fault,
    identity_key,
    required,
)
from .import_csv_rows import _CsvContext, _process_row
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


def _resolve_delimiter(content: str, delimiter: str, out: ImportResult) -> str | None:
    if delimiter == "auto":
        detected = _detect_delimiter(content)
        if detected is None:
            out["errors"].append(
                "no delimiter found in the header line: the file is not "
                "separated by commas, semicolons, or tabs, so the "
                "delimiter is wrong or the file is not CSV; "
                "nothing was imported"
            )
            return None
        return detected
    if delimiter not in (",", ";", "\t"):
        out["errors"].append(
            f"delimiter {delimiter!r} is not comma, semicolon, or tab; "
            "nothing was imported"
        )
        return None
    return delimiter


def _validated_header(
    fieldnames: Sequence[str],
    cols: dict[str, str],
    delimiter_name: str,
    out: ImportResult,
) -> list[str] | None:
    # Header names are read as typed: a blank name would land every
    # unnamed column under the same empty key, so a second unnamed
    # column silently replaces the first, and a whitespace control
    # character around a name would strip to a column nobody wrote
    # cleanly. Both refuse the whole file by name.
    header_problems: list[str] = []
    for position, raw_name in enumerate(fieldnames, start=1):
        fault = field_fault(raw_name, "text")
        if fault is not None and fault["reason"] == "control":
            control = required(fault["char"], "control character in a header fault")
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
        return None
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
        return None
    if cols["id"] not in header:
        out["errors"].append(
            f"header {header} has no id column {cols['id']!r} when read "
            f"with a {delimiter_name} delimiter; confirm the column names "
            "and the delimiter at import; nothing was imported"
        )
        return None
    if cols["text"] not in header and cols["image"] not in header:
        out["errors"].append(
            f"header {header} has neither the text column {cols['text']!r} "
            f"nor the image column {cols['image']!r}; confirm the column "
            "names at import; nothing was imported"
        )
        return None
    if cols["date"] and cols["date"] not in header:
        out["errors"].append(
            f"header {header} has no date column {cols['date']!r}; "
            "confirm the column names at import; nothing was imported"
        )
        return None
    return header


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
    resolved = _resolve_delimiter(content, delimiter, out)
    if resolved is None:
        return out
    delimiter = resolved
    out["delimiter"] = delimiter
    delimiter_name = {",": "comma", ";": "semicolon", "\t": "tab"}[delimiter]
    if csv.field_size_limit() < import_common.CSV_FIELD_LIMIT:
        csv.field_size_limit(import_common.CSV_FIELD_LIMIT)
    # Python 3.10's csv reader refuses a line holding NUL; 3.12
    # reads it. NUL is stored exactly with a warning (see
    # _process_row), so it travels through the reader as a private
    # placeholder absent from the file and is restored per row.
    nul_placeholder = ""
    if "\x00" in content:
        for code in range(0xE000, 0xF900):
            if chr(code) not in content:
                nul_placeholder = chr(code)
                break
        content = content.replace("\x00", nul_placeholder)
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), delimiter=delimiter)
    fieldnames = reader.fieldnames
    if nul_placeholder and fieldnames:
        fieldnames = [name.replace(nul_placeholder, "\x00") for name in fieldnames]
        reader.fieldnames = fieldnames
    if not fieldnames:
        out["errors"].append("CSV file has no header row; nothing was read")
        return out
    header = _validated_header(fieldnames, cols, delimiter_name, out)
    if header is None:
        return out
    ctx = _CsvContext(
        cols=cols,
        header=header,
        label_set=label_set,
        existing_annotator=existing_annotator,
        annotator_map=annotator_map,
        date_order=date_order,
    )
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
        if nul_placeholder:
            row = {
                key: (
                    value.replace(nul_placeholder, "\x00")
                    if isinstance(value, str)
                    else [
                        item.replace(nul_placeholder, "\x00")
                        if isinstance(item, str)
                        else item
                        for item in value
                    ]
                    if isinstance(value, list)
                    else value
                )
                for key, value in row.items()
            }
        if all(v is None or str(v).strip() == "" for v in row.values()):
            continue
        _process_row(row, line, ctx, out, seen_ids)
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
