"""Row shapes for store_projects_archive.

The TypedDicts name every stored column the archive methods return,
checked against store_core_schema; the builders narrow each sqlite
row field by field instead of assuming its shape. Behavior unchanged.
"""

import sqlite3
from typing import TypedDict

from .store_periods_split import MonthTotalsRow

# The month totals a restore drill regenerates and compares.
DrillTotals = MonthTotalsRow


class ArchiveRow(TypedDict):
    """One archives table row, as list_archives returns it."""

    id: int
    period: str
    period_start: str
    period_end: str
    version_no: int
    path: str
    manifest_sha256: str
    retention_until: str
    note: str | None
    created_by: str
    created_at: str
    verified_at: str | None
    drill_at: str | None
    drill_result: str | None


class TombstoneRow(TypedDict):
    """One tombstones table row, as list_tombstones returns it."""

    id: int
    period: str
    archive_id: int | None
    manifest_sha256: str
    reason: str
    actor: str
    created_at: str
    retained_shared: str


class ArchiveFileEntry(TypedDict):
    """One file named in an archive manifest, with its hash and size."""

    path: str
    sha256: str
    size_bytes: int


class ArchiveCheck(TypedDict):
    """Verifying one archive bundle: ok, every error found, and the
    manifest as read back (None when it could not be read)."""

    ok: bool
    errors: list[str]
    manifest: dict[str, object] | None


class VerifyArchiveResult(ArchiveCheck):
    """verify_archive's answer: the bundle check plus the archive row
    as recorded after the check."""

    archive: ArchiveRow | None


class DrillMonth(TypedDict):
    """The part of store.month's aggregate the drill reads."""

    totals: DrillTotals


class DrillResult(TypedDict):
    """drill_archive's answer: whether the drill copy regenerates the
    manifest totals, where it went, and the archive row after."""

    ok: bool
    target_path: str
    totals: DrillTotals
    mismatches: list[str]
    archive: ArchiveRow | None


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _archive_row(row: sqlite3.Row) -> ArchiveRow:
    return {
        "id": int(row["id"]),
        "period": str(row["period"]),
        "period_start": str(row["period_start"]),
        "period_end": str(row["period_end"]),
        "version_no": int(row["version_no"]),
        "path": str(row["path"]),
        "manifest_sha256": str(row["manifest_sha256"]),
        "retention_until": str(row["retention_until"]),
        "note": _opt_str(row["note"]),
        "created_by": str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "verified_at": _opt_str(row["verified_at"]),
        "drill_at": _opt_str(row["drill_at"]),
        "drill_result": _opt_str(row["drill_result"]),
    }


def _tombstone_row(row: sqlite3.Row) -> TombstoneRow:
    return {
        "id": int(row["id"]),
        "period": str(row["period"]),
        "archive_id": _opt_int(row["archive_id"]),
        "manifest_sha256": str(row["manifest_sha256"]),
        "reason": str(row["reason"]),
        "actor": str(row["actor"]),
        "created_at": str(row["created_at"]),
        "retained_shared": str(row["retained_shared"]),
    }
