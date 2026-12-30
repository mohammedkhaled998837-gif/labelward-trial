"""Shared import rules: identity, decoding, dates, annotation checks.

Every format parser (Label Studio, COCO, CSV) reads through these
helpers so identity, field limits, and error wording stay the same
whichever file the lead imports.
"""

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal

from .import_common_annotations import (
    _conflict_errors,
    _dedupe_annotations,
    _resolve_annotator,
    _span_offsets,
    _validate_annotation,
)
from .import_common_fields import (
    _ISO_DATE,
    _SLASH_DATE,
    _fault,
    entry_faults,
    extra_fields_fault,
    field_fault,
    metadata_fault,
    nested_control_fault,
    read_date,
)
from .import_common_fields import required as required
from .import_common_reading import (
    _id_text,
    _is_number,
    _label_list,
    _load_json_import,
    _loads_no_duplicate_keys,
    _resolve_label,
    _result,
    canonical_name,
    control_char,
    decode_content,
    id_control_char,
    identity_key,
)
from .import_common_types import FieldFault, ImportedAnnotation, ImportResult

# Deliberate field limit: a 2 MB task text imports; a field past
# this is reported by line/record instead of crashing the request
# (the csv module default is 128 KiB and raises _csv.Error). The
# same named limit applies to Label Studio text/image fields, so no
# format stores a field of unbounded size silently.
MAX_FIELD_CHARS = 16 * 1024 * 1024
CSV_FIELD_LIMIT = MAX_FIELD_CHARS

# Label and task identity at import is canonical, exactly as for
# batch/project/labeler names and instruction-set labels in the
# store: NFC, format characters removed, whitespace runs collapsed,
# case-insensitive. A
# look-alike spelling is the same label/task, never a second one
# splitting agreement, finals, or the delivery denominator.
MAX_LABEL_CHARS = 300


def imported_share_percent(imported: int, read: int) -> Decimal | None:
    """Imported records as a percent of records read, two
    decimals half-up beside the read/imported/rejected counts.
    No records read is undefined, never 0; zero imported from
    records read is a true 0.00. No target share is set."""
    if read == 0:
        return None
    return (Decimal(imported) * 100 / Decimal(read)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def imported_share_text(imported: int, read: int) -> str:
    share = imported_share_percent(imported, read)
    return "undefined" if share is None else format(share, ".2f")


def imported_share_cell(report: Mapping[str, object]) -> str:
    text = imported_share_text(
        int(str(report["records_imported"])), int(str(report["records_read"]))
    )
    return "" if text == "undefined" else text


def _csv_cell(value: object) -> str:
    """Neutralise spreadsheet formula injection in an exported CSV cell.

    A cell whose first character (after any spaces) is one of = + - @, or
    that starts with a tab or carriage return, is read as a formula by
    Excel/Sheets when the exported file is opened there. Prefixing a
    single quote makes the spreadsheet show the text as written.
    """
    text = "" if value is None else str(value)
    if text[:1] in ("\t", "\r") or text.lstrip(" ")[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text


IMPORT_REPORT_CSV_HEADER = [
    "report_id",
    "batch_name",
    "source_format",
    "encoding",
    "delimiter",
    "records_read",
    "records_imported",
    "records_rejected",
    "imported_share_percent",
]


def import_report_csv_cells(report: Mapping[str, object]) -> list[object]:
    """The import report fields every import CSV starts with,
    formula cells escaped."""
    return [
        _csv_cell(report["id"]),
        _csv_cell(report["batch_name"]),
        _csv_cell(report["source_format"]),
        _csv_cell(report["encoding"] or ""),
        _csv_cell(report["delimiter"] or ""),
        _csv_cell(report["records_read"]),
        _csv_cell(report["records_imported"]),
        _csv_cell(report["records_rejected"]),
        _csv_cell(imported_share_cell(report)),
    ]


__all__ = [
    "CSV_FIELD_LIMIT",
    "FieldFault",
    "ImportedAnnotation",
    "ImportResult",
    "MAX_FIELD_CHARS",
    "MAX_LABEL_CHARS",
    "_ISO_DATE",
    "_SLASH_DATE",
    "_conflict_errors",
    "_dedupe_annotations",
    "_fault",
    "_id_text",
    "_is_number",
    "_label_list",
    "_load_json_import",
    "_loads_no_duplicate_keys",
    "_resolve_annotator",
    "_resolve_label",
    "_result",
    "_span_offsets",
    "_validate_annotation",
    "canonical_name",
    "control_char",
    "decode_content",
    "entry_faults",
    "extra_fields_fault",
    "field_fault",
    "id_control_char",
    "identity_key",
    "metadata_fault",
    "nested_control_fault",
    "read_date",
]
