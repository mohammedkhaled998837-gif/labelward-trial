"""Row shapes every import format parser returns and stores."""

from typing import TypedDict


class ImportResult(TypedDict):
    """What every format parser returns: items plus named errors."""

    items: list[dict[str, object]]
    errors: list[str]
    warnings: list[str]
    delimiter: str | None
    records_read: int
    records_rejected: int
    annotations_read: int
    annotations_imported: int
    annotations_rejected: int
    annotations_cancelled: int
    labels_from_file: list[str] | None


class ImportedAnnotation(TypedDict):
    """One checked annotation as stored from an import file.

    A cancelled annotation carries no label: label is None exactly
    when cancelled is true, never an empty string posing as one.
    """

    annotator: str
    label: str | None
    bbox: list[float] | None
    coord: str | None
    cancelled: bool
    extra: dict[str, object]


class FieldFault(TypedDict):
    """Why a present field value is refused, for the caller to name."""

    reason: str
    char: str | None
    index: int | None
    entry: object
