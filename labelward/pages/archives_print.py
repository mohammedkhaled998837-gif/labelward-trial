"""Printable archives and tombstones register (Periods screen).

Both read the same store.list_archives and store.list_tombstones
rows as the Periods screen, so the paper retention register
cannot disagree with the screen; the periods sheet prints one
chosen period and the issued list, not this register.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_projects_archive_types import ArchiveRow, TombstoneRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def archive_drill_share_percent(
    archives: Sequence[ArchiveRow],
) -> Decimal | None:
    """Drill share of year archives: archives with a recorded
    restore drill over all archives, two decimals half-up. No
    archive means undefined, never 0; archives with no drill yet
    are a true 0.00%. No drill-share target is imposed."""
    if not archives:
        return None
    drilled = sum(1 for a in archives if a["drill_at"])
    return (Decimal(drilled) * 100 / Decimal(len(archives))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def archive_drill_share_text(archives: Sequence[ArchiveRow]) -> str:
    share = archive_drill_share_percent(archives)
    return "undefined" if share is None else f"{share:.2f}%"


def median_archives_per_creator(
    archives: Sequence[ArchiveRow],
) -> Fraction | None:
    """Median recorded archive count per named creator in the
    register: each such creator weighted equally; the middle
    count, or the mean of the two middle counts for an even
    creator count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An archive with no
    recorded creator stays outside the median, with no creator
    invented for it; a creator with no archive is not invented
    as a zero; with no named creator at all the median is
    undefined, never 0. Tombstones are not archives and stay
    outside. No typical archive count is invented."""
    counts = sorted(
        Counter(
            a["created_by"].strip()
            for a in archives
            if a["created_by"] and a["created_by"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_archives_per_creator_text(
    archives: Sequence[ArchiveRow],
) -> str:
    median = median_archives_per_creator(archives)
    return "undefined" if median is None else f"{float(median):.2f}"


class ArchivesPrintStore(Protocol):
    def list_archives(self) -> list[ArchiveRow]: ...

    def list_tombstones(self) -> list[TombstoneRow]: ...


class ArchivesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ArchivesPrintStore: ...

    def archives_print_page(self) -> bytes:
        """The retention register as a clean printed sheet: every
        archived year and deleted year, no form."""
        archives = self.store.list_archives()
        tombstones = self.store.list_tombstones()
        verified = sum(1 for a in archives if a["verified_at"])
        archive_rows = (
            "".join(
                f"<tr><td>{esc(a['period'])} v{a['version_no']}</td>"
                f'<td dir="auto">{esc(a["path"])}</td>'
                f"<td>retention until {esc(a['retention_until'])}</td>"
                "<td>"
                + (
                    "verified " + esc(a["verified_at"])
                    if a["verified_at"]
                    else "NOT verified"
                )
                + "</td>"
                f"<td>{esc(a['drill_result'] or 'no drill yet')}"
                f"{' ' + esc(a['drill_at']) if a['drill_at'] else ''}</td>"
                f'<td dir="auto">{esc(a["created_by"])}</td>'
                f"<td>{esc(a['created_at'])}</td>"
                f'<td dir="auto">{esc(a["note"] or "")}</td>'
                f"<td><code>{esc(a['manifest_sha256'])}</code></td></tr>"
                for a in archives
            )
            or '<tr><td colspan="9">None archived yet.</td></tr>'
        )
        tombstone_rows = (
            "".join(
                f"<tr><td>{esc(t['period'])}</td>"
                f"<td>{esc(t['created_at'])}</td>"
                f'<td dir="auto">{esc(t["actor"])}</td>'
                f'<td dir="auto">{esc(t["reason"])}</td>'
                f"<td><code>{esc(t['manifest_sha256'])}</code></td>"
                f'<td dir="auto">{esc(t["retained_shared"])}</td></tr>'
                for t in tombstones
            )
            or '<tr><td colspan="6">No year deleted.</td></tr>'
        )
        body = (
            print_head("Printable archives and tombstones", "56rem")
            + f"""<p class="no-print"><a href="/periods">Back to Periods</a>
<a href="/periods/archives.csv">Download archives register as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable archives and tombstones</h1>
<p>Archives {len(archives)} (verified {verified}, not verified
{len(archives) - verified}), drill share {archive_drill_share_text(archives)}
(archives with a recorded
restore drill over all archives; no drill-share target is
imposed). Median archives per creator: {median_archives_per_creator_text(archives)}
(median recorded archive count per named creator, each such
creator weighted equally; an archive with no recorded creator
stays outside, a creator with no archive is not invented as a
zero, and no typical archive count is invented).
Tombstones {len(tombstones)}.
The same register as the Periods screen, read now; printing it
archives and deletes nothing, and an unverified archive or a
missing drill stays named as recorded.</p>
<h2>Archives</h2>
<table><tr><th>Year</th><th>Bundle</th><th>Retention</th>
<th>Verified</th><th>Drill</th><th>Archived by</th><th>When</th>
<th>Note</th><th>Manifest SHA-256</th></tr>{archive_rows}</table>
<h2>Tombstones</h2>
<table><tr><th>Year</th><th>Deleted</th><th>By</th><th>Reason</th>
<th>Manifest SHA-256</th><th>Retained shared</th></tr>
{tombstone_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def archives_csv(self) -> str:
        """One row per archive and per tombstone, same rows as
        the sheet."""
        archives = self.store.list_archives()
        share = archive_drill_share_percent(archives)
        median_text = median_archives_per_creator_text(archives)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "kind",
                "period",
                "version",
                "path_or_reason",
                "retention_until",
                "verified_at",
                "drill_result",
                "drill_at",
                "actor",
                "created_at",
                "note_or_retained_shared",
                "manifest_sha256",
                "drill_share_percent",
                "median_archives_per_creator",
            ]
        )
        for a in archives:
            writer.writerow(
                [
                    "archive",
                    _csv_cell(a["period"]),
                    a["version_no"],
                    _csv_cell(a["path"]),
                    _csv_cell(a["retention_until"]),
                    _csv_cell(a["verified_at"] or ""),
                    _csv_cell(a["drill_result"] or "no drill yet"),
                    _csv_cell(a["drill_at"] or ""),
                    _csv_cell(a["created_by"]),
                    _csv_cell(a["created_at"]),
                    _csv_cell(a["note"] or ""),
                    _csv_cell(a["manifest_sha256"]),
                    "" if share is None else f"{share:.2f}",
                    median_text,
                ]
            )
        for t in self.store.list_tombstones():
            writer.writerow(
                [
                    "tombstone",
                    _csv_cell(t["period"]),
                    "",
                    _csv_cell(t["reason"]),
                    "",
                    "",
                    "",
                    "",
                    _csv_cell(t["actor"]),
                    _csv_cell(t["created_at"]),
                    _csv_cell(t["retained_shared"]),
                    _csv_cell(t["manifest_sha256"]),
                    "" if share is None else f"{share:.2f}",
                    median_text,
                ]
            )
        return out.getvalue()
