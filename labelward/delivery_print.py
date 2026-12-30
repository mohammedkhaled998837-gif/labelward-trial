"""Printable delivery note: one section per frozen delivery version.

The note is read back from the recorded delivery versions and
their frozen files exactly as delivered: version, kind, status
(current, superseded, or withdrawn), who delivered and when, the
recorded note, and every file with its format, filename,
delivered/excluded counts, and full SHA-256. Counts belong to
each file and are never summed across formats, because the same
tasks repeat in every format of a version. Nothing here creates,
changes, or recalls a delivery.

Beside the version and file counts, the median delivered tasks
per delivered file is the middle recorded delivered count among
the note's files (the mean of the two middle counts for an even
file count), each file weighted equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
With no delivered file it is undefined, never 0, and no typical
file size is set. `median_delivered_tasks_per_file` rides on
every delivery-note CSV row as the last column.
"""

import io
from collections.abc import Iterable
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_common import _csv_cell
from .store_delivery_types import (
    DeliveryFileBase,
    DeliveryRow,
    DeliveryVersionRow,
)

NoteFile = DeliveryFileBase


class NoteVersion(TypedDict):
    version_no: int | None
    kind: str
    status: str
    reason: str | None
    created_by: str | None
    created_at: str
    recorded_date: str | None
    files: list[NoteFile]


class DeliveryPrintReport(TypedDict):
    rows: list[NoteVersion]
    versions: int
    files: int
    current_version_no: int | None


def median_delivered_tasks_per_file(
    counts: Iterable[int],
) -> Fraction | None:
    """Middle delivered count among the note's files, exact.

    Each delivered file counts once with equal weight; the mean
    of the two middle counts for an even file count, after the
    NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location. No delivered file is undefined, never
    0, and no typical file size is set.
    """
    ordered = sorted(counts)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Fraction(ordered[middle])
    return Fraction(ordered[middle - 1] + ordered[middle], 2)


def median_delivered_tasks_text(report: DeliveryPrintReport) -> str:
    median = median_delivered_tasks_per_file(
        note_file["delivered_count"]
        for row in report["rows"]
        for note_file in row["files"]
    )
    return "undefined" if median is None else exact_decimal_text(median)


def _note_file(row: DeliveryRow) -> NoteFile:
    return {
        "id": row["id"],
        "format": row["format"],
        "filename": row["filename"],
        "sha256": row["sha256"],
        "delivered_count": row["delivered_count"],
        "excluded_count": row["excluded_count"],
        "note": row["note"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "recorded_date": row["recorded_date"],
        "supersedes_id": row["supersedes_id"],
    }


def delivery_print_report(
    versions: list[DeliveryVersionRow], deliveries: list[DeliveryRow]
) -> DeliveryPrintReport:
    rows: list[NoteVersion] = []
    grouped: dict[int | None, list[NoteFile]] = {}
    for delivery in deliveries:
        grouped.setdefault(delivery["version_no"], []).append(_note_file(delivery))
    known: set[int | None] = set()
    current: int | None = None
    for version in versions:
        known.add(version["version_no"])
        if version["status"] == "current":
            current = version["version_no"]
        rows.append(
            {
                "version_no": version["version_no"],
                "kind": version["kind"],
                "status": version["status"],
                "reason": version["reason"],
                "created_by": version["created_by"],
                "created_at": version["created_at"],
                "recorded_date": version["recorded_date"],
                "files": grouped.get(version["version_no"], []),
            }
        )
    for version_no in sorted(grouped, key=lambda no: (no is None, no or 0)):
        if version_no not in known:
            files = grouped[version_no]
            rows.append(
                {
                    "version_no": version_no,
                    "kind": "unversioned",
                    "status": "recorded",
                    "reason": None,
                    "created_by": files[0]["created_by"],
                    "created_at": files[0]["created_at"],
                    "recorded_date": files[0]["recorded_date"],
                    "files": files,
                }
            )
    return {
        "rows": rows,
        "versions": len(rows),
        "files": len(deliveries),
        "current_version_no": current,
    }


def delivery_print_csv(report: DeliveryPrintReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "version_no",
            "kind",
            "status",
            "version_created_by",
            "version_created_at",
            "file_id",
            "format",
            "filename",
            "delivered_count",
            "excluded_count",
            "sha256",
            "note",
            "created_by",
            "recorded_date",
            "supersedes_id",
            "median_delivered_tasks_per_file",
        ]
    )
    median_text = median_delivered_tasks_text(report)
    for row in report["rows"]:
        if not row["files"]:
            writer.writerow(
                [
                    "" if row["version_no"] is None else row["version_no"],
                    _csv_cell(row["kind"]),
                    _csv_cell(row["status"]),
                    _csv_cell(row["created_by"] or ""),
                    _csv_cell(row["created_at"]),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    median_text,
                ]
            )
        for note_file in row["files"]:
            writer.writerow(
                [
                    "" if row["version_no"] is None else row["version_no"],
                    _csv_cell(row["kind"]),
                    _csv_cell(row["status"]),
                    _csv_cell(row["created_by"] or ""),
                    _csv_cell(row["created_at"]),
                    note_file["id"],
                    _csv_cell(note_file["format"]),
                    _csv_cell(note_file["filename"]),
                    note_file["delivered_count"],
                    note_file["excluded_count"],
                    _csv_cell(note_file["sha256"]),
                    _csv_cell(note_file["note"] or ""),
                    _csv_cell(note_file["created_by"] or ""),
                    _csv_cell(note_file["recorded_date"] or ""),
                    ""
                    if note_file["supersedes_id"] is None
                    else note_file["supersedes_id"],
                    median_text,
                ]
            )
    return out.getvalue()
