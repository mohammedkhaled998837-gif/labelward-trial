"""Batch importers: Label Studio JSON, COCO JSON, and CSV task lists.

Formats:
- Label Studio export JSON / JSON-MIN: https://labelstud.io/guide/export.html
  and https://labelstud.io/guide/task_format.html
- COCO JSON: https://cocodataset.org/dataset/format-data.htm
- CSV: the team's own spreadsheet export; column names are confirmed by
  the QA lead at import (the mapping is a parameter, never guessed here).

Every importer reads the whole file and reports every error at once, each
with its line number (CSV) or record number (JSON, counting from 1 in file
order). Valid records are imported; invalid ones are rejected and counted.
For Label Studio and CSV a bad annotation (unknown label, missing or
unusable annotator, empty choice) rejects its whole record, so a task is
never imported carrying half of what the file said about it. For COCO,
images and annotations are separate records and are counted separately.
An import that brought in nothing is reported as exactly that, never as a
success.

Annotator identity: Label Studio's ``completed_by`` is a user ID number,
not a name, so the QA lead names each ID at import (``annotator_map``);
the program never invents a name for an ID. A cancelled annotation
(``was_cancelled: true``) is recorded as cancelled and never counted as a
label.

Dates: originals are kept unchanged. When the lead names a date field, it
is checked: ISO ``YYYY-MM-DD`` always reads as year-month-day; a slash
date ``A/B/YYYY`` reads day-first or month-first only when one side is
above 12 (unambiguous) or when the lead chose the order at import
(``date_order``). A date that cannot be read, or whose order would have
to be guessed, is an error with its line/record number. The normalized
ISO date is stored alongside the original.

Normalized item shape:
    {external_id, text, image, width, height, metadata, source,
     annotations: [{annotator, label, bbox, coord, cancelled, extra}]}
``bbox`` is [x, y, width, height]; ``coord`` is "pixels" (COCO) or
"percent" (Label Studio rectanglelabels, percentages of the image size).
"""

import sys
import types

from . import import_common
from .import_coco import parse_coco
from .import_common import (
    MAX_LABEL_CHARS,
    canonical_name,
    decode_content,
    identity_key,
    read_date,
)
from .import_csv import DEFAULT_CSV_COLUMNS, parse_csv, parse_import
from .import_label_studio import parse_label_studio

__all__ = [
    "CSV_FIELD_LIMIT",
    "DEFAULT_CSV_COLUMNS",
    "MAX_FIELD_CHARS",
    "MAX_LABEL_CHARS",
    "canonical_name",
    "decode_content",
    "identity_key",
    "parse_coco",
    "parse_csv",
    "parse_import",
    "parse_label_studio",
    "read_date",
]


class _ImportersModule(types.ModuleType):
    """Field limits live in import_common; writes here forward there.

    The parsers read the limits from import_common at call time, so
    setting importers.MAX_FIELD_CHARS (as tests and callers always
    could) must change the limit the parsers actually enforce.
    """

    @property
    def MAX_FIELD_CHARS(self) -> int:
        return import_common.MAX_FIELD_CHARS

    @MAX_FIELD_CHARS.setter
    def MAX_FIELD_CHARS(self, value: int) -> None:
        import_common.MAX_FIELD_CHARS = value

    @property
    def CSV_FIELD_LIMIT(self) -> int:
        return import_common.CSV_FIELD_LIMIT

    @CSV_FIELD_LIMIT.setter
    def CSV_FIELD_LIMIT(self, value: int) -> None:
        import_common.CSV_FIELD_LIMIT = value


sys.modules[__name__].__class__ = _ImportersModule

# Seed the module dict with the current limits: the properties above
# shadow these entries on every read, and their presence makes
# attribute patching restore the old limit through the setter
# instead of deleting the name.
MAX_FIELD_CHARS = import_common.MAX_FIELD_CHARS
CSV_FIELD_LIMIT = import_common.CSV_FIELD_LIMIT
