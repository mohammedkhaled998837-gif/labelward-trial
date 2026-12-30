"""Printable issued reports register and CSV (Periods screen).

Both read the same store.list_issued_periods rows as the Issued
reports section of the Periods screen, in the same order, so the
paper register cannot disagree with the screen; each version's
own frozen sheet already prints separately.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_periods_issue_types import IssuedPeriodRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_versions_per_issued_period(
    issued: Sequence[IssuedPeriodRow],
) -> Fraction | None:
    """Median version count per issued period over the register
    rows: each issued period (level and period start) weighted
    equally, withdrawn versions included because each is still a
    version in the register; the middle count, or the mean of the
    two middle counts for an even period count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). With no issued period the median is undefined,
    never 0. No typical version count is invented."""
    counts = sorted(Counter((r["level"], r["period_start"]) for r in issued).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_versions_per_issued_period_text(
    issued: Sequence[IssuedPeriodRow],
) -> str:
    median = median_versions_per_issued_period(issued)
    return "undefined" if median is None else f"{float(median):.2f}"


def standing_share_percent(
    issued: list[IssuedPeriodRow],
) -> Decimal | None:
    """Standing share of issued report versions: versions with
    status issued over all versions, withdrawn versions staying
    in the denominator, two decimals half-up. No versions means
    undefined, never 0; every version withdrawn is a true
    0.00%. No target share is set."""
    if not issued:
        return None
    standing = sum(1 for r in issued if r["status"] == "issued")
    return (Decimal(standing) * 100 / Decimal(len(issued))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def standing_share_text(issued: list[IssuedPeriodRow]) -> str:
    share = standing_share_percent(issued)
    return "undefined" if share is None else f"{share:.2f}%"


class IssuedReportsPrintStore(Protocol):
    def list_issued_periods(self) -> list[IssuedPeriodRow]: ...


class IssuedReportsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> IssuedReportsPrintStore: ...

    def issued_reports_print_page(self) -> bytes:
        """Every issued version as a clean printed register, in
        screen order, no form. Printing it issues nothing."""
        issued = self.store.list_issued_periods()
        standing = sum(1 for r in issued if r["status"] == "issued")
        withdrawn = sum(1 for r in issued if r["status"] == "withdrawn")
        median_text = median_versions_per_issued_period_text(issued)
        rows = (
            "".join(
                f"<tr><td>{esc(r['level'])}</td>"
                f"<td>{esc(r['period_start'][:7])}</td>"
                f"<td>v{r['version_no']}</td><td>{esc(r['status'])}"
                + (
                    f" by {esc(r['withdrawn_by'] or '')}: "
                    f"{esc(r['withdraw_reason'] or '')}"
                    if r["status"] == "withdrawn"
                    else ""
                )
                + "</td>"
                f'<td dir="auto">{esc(r["issuer"])}</td>'
                f"<td>{esc(r['issued_date'])}</td>"
                f"<td><code>{esc(r['md_sha256'][:12])}…</code>"
                + (
                    ""
                    if r.get("hash_ok", True)
                    else " <strong>hash mismatch — files not served</strong>"
                )
                + "</td></tr>"
                for r in issued
            )
            or '<tr><td colspan="7">No report has been issued yet.</td></tr>'
        )
        body = (
            print_head("Printable issued reports", "56rem")
            + f"""<p class="no-print"><a href="/periods">Back to periods</a>
<a href="/periods/issued.csv">Download issued reports as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable issued reports</h1>
<p>Issued reports {len(issued)}: issued {standing},
withdrawn {withdrawn}, standing share {standing_share_text(issued)}
(issued versions over all versions, withdrawn versions staying
in the denominator; no target share is set).
Median versions per issued period: {median_text}
(the middle version count per issued period, withdrawn versions
included; NIST/SEMATECH e-Handbook 1.3.5.1, no typical version
count imposed). Every issued month, quarter, and year
version in the same order as the Periods screen, withdrawn
versions named with who and why; printing it issues nothing.</p>
<table><tr><th>Level</th><th>Period</th><th>Version</th>
<th>Status</th><th>Issuer</th><th>Date</th><th>SHA-256</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def issued_reports_csv(self) -> str:
        """The same register as CSV, in screen order."""
        issued = self.store.list_issued_periods()
        median_text = median_versions_per_issued_period_text(issued)
        share = standing_share_percent(issued)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "id",
                "level",
                "period",
                "version",
                "status",
                "issuer",
                "issued_date",
                "sha256",
                "withdrawn_by",
                "withdraw_reason",
                "median_versions_per_issued_period",
                "standing_share_percent",
            ]
        )
        for r in issued:
            writer.writerow(
                [
                    r["id"],
                    _csv_cell(r["level"]),
                    r["period_start"][:7],
                    r["version_no"],
                    _csv_cell(r["status"]),
                    _csv_cell(r["issuer"]),
                    r["issued_date"],
                    r["md_sha256"],
                    _csv_cell(r["withdrawn_by"] or ""),
                    _csv_cell(r["withdraw_reason"] or ""),
                    median_text,
                    "" if share is None else f"{share:.2f}",
                ]
            )
        return out.getvalue()
