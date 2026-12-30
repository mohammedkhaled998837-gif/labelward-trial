"""Wage corrections sheet and CSV for one pay statement.

Moved verbatim out of wages_statement.py (sheet 5745) so neither
module sits over 500 lines; no behaviour change.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_wages import (
    WageHistoryRow,
    WageStatementRow,
    _pay,
    exact_difference,
    exact_quantize,
    exact_sum,
)
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class WagesCorrectionsStore(Protocol):
    """The store surface the wage corrections pages use."""

    def get_wage_statement(self, statement_id: int) -> WageStatementRow | None: ...

    def wage_entry_history(self, entry_id: int) -> list[WageHistoryRow]: ...


def median_wage_corrections_per_entry(
    correction_counts: Sequence[int],
) -> Fraction | None:
    """Median correction count per corrected entry in the
    statement: each such entry weighted equally; the middle
    count, or the mean of the two middle counts for an even
    entry count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An entry nobody
    corrected is not in the register and is not invented as a
    zero; with no correction at all the median is undefined,
    never 0. No typical correction count is imposed."""
    counts = sorted(correction_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_wage_corrections_per_entry_text(
    corrections: Sequence[dict[str, str]],
) -> str:
    median = median_wage_corrections_per_entry(
        list(Counter(r["labeler"] for r in corrections).values())
    )
    return "undefined" if median is None else f"{float(median):.2f}"


class WagesCorrectionsPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> WagesCorrectionsStore: ...

    def _wage_corrections(self, statement: WageStatementRow) -> list[dict[str, str]]:
        """The statement screen's Correction history rows, oldest
        correction first, with old/new pay at the statement's own
        declared rounding so the change is exact Decimal."""
        places = statement["decimal_places"]

        def pay(hours: str, rate: str) -> Decimal:
            return _pay(Decimal(hours), Decimal(rate), places)

        rows: list[tuple[int, dict[str, str]]] = []
        for entry in statement["entries"]:
            standing = (
                f"cancelled: {entry['cancel_reason']} (by {entry['cancelled_by']})"
                if entry["cancelled_at"]
                else "active"
            )
            for change in self.store.wage_entry_history(entry["id"]):
                old_pay = pay(change["old_hours"], change["old_hourly_rate"])
                new_pay = pay(change["new_hours"], change["new_hourly_rate"])
                rows.append(
                    (
                        change["id"],
                        {
                            "labeler": entry["labeler_name"],
                            "old_hours": change["old_hours"],
                            "old_hourly_rate": change["old_hourly_rate"],
                            "old_pay": format(old_pay, "f"),
                            "new_hours": change["new_hours"],
                            "new_hourly_rate": change["new_hourly_rate"],
                            "new_pay": format(new_pay, "f"),
                            "pay_change": format(
                                exact_difference(new_pay, old_pay), "f"
                            ),
                            "reason": change["reason"],
                            "actor": change["actor"],
                            "at": change["created_at"],
                            "entry_standing": standing,
                        },
                    )
                )
        return [row for _id, row in sorted(rows)]

    def wage_corrections_print_page(self, statement_id: int) -> bytes | None:
        """Every correction to this statement's entries on one clean
        sheet: old hours/rate/pay to new, the exact change, reason
        and who, no form. A cancelled entry or statement stays
        named; this is an audit sheet, not a payable statement."""
        statement = self.store.get_wage_statement(statement_id)
        if statement is None:
            return None
        corrections = self._wage_corrections(statement)
        total_change = exact_quantize(
            exact_sum(Decimal(r["pay_change"]) for r in corrections),
            statement["decimal_places"],
        )
        signed = f"{total_change:+f}"
        entries_corrected = len({r["labeler"] for r in corrections})
        cancelled_note = (
            f"<p>This statement is cancelled: "
            f"{esc(statement['cancel_reason'])} "
            f"(by {esc(statement['cancelled_by'])}).</p>"
            if statement["cancelled_at"]
            else ""
        )
        rows = (
            "".join(
                f"<tr><td>{esc(r['labeler'])}</td>"
                f"<td>{esc(r['old_hours'])} h x {esc(r['old_hourly_rate'])}"
                f" = {r['old_pay']}</td>"
                f"<td>{esc(r['new_hours'])} h x {esc(r['new_hourly_rate'])}"
                f" = {r['new_pay']}</td>"
                f"<td>{Decimal(r['pay_change']):+f}</td>"
                f'<td dir="auto">{esc(r["reason"])}</td>'
                f"<td>{esc(r['actor'])}</td>"
                f"<td>{esc(r['at'])}</td>"
                f"<td>{esc(r['entry_standing'])}</td></tr>"
                for r in corrections
            )
            or '<tr><td colspan="8">No entry has been corrected yet.</td></tr>'
        )
        body = (
            print_head(
                f"Printable wage corrections — statement #{statement_id}", "56rem"
            )
            + f"""<p class="no-print"><a href="/wages/{statement_id}">Back to the
statement screen</a>
<a href="/wages/{statement_id}/corrections.csv">Download wage
corrections as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable wage corrections — statement #{statement_id}</h1>
<p>Period {esc(statement["period_start"])} to
{esc(statement["period_end"])}, currency
{esc(statement["currency"])}, pay rounded half-up to
{statement["decimal_places"]} decimal places per line.
Corrections {len(corrections)} · entries corrected {entries_corrected}
· total change {signed} {esc(statement["currency"])}.
Median corrections per corrected entry: {
                _median_wage_corrections_per_entry_text(corrections)
            }. The same
corrections as the
statement screen's Correction history; old and new pay use the
statement's declared rounding, and a cancelled entry stays named
with its reason.</p>
{cancelled_note}
<table><tr><th>Labeler</th><th>Was</th><th>Now</th>
<th>Pay change</th><th>Reason</th><th>Corrected by</th><th>At</th>
<th>Entry standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def wage_corrections_csv(self, statement_id: int) -> bytes | None:
        """One row per correction, same rows as the sheet."""
        statement = self.store.get_wage_statement(statement_id)
        if statement is None:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "statement",
                "period_start",
                "period_end",
                "currency",
                "labeler",
                "old_hours",
                "old_hourly_rate",
                "old_pay",
                "new_hours",
                "new_hourly_rate",
                "new_pay",
                "pay_change",
                "reason",
                "actor",
                "at",
                "entry_standing",
                "median_wage_corrections_per_entry",
            ]
        )
        corrections = self._wage_corrections(statement)
        median_text = _median_wage_corrections_per_entry_text(corrections)
        for r in corrections:
            writer.writerow(
                [
                    statement_id,
                    statement["period_start"],
                    statement["period_end"],
                    _csv_cell(statement["currency"]),
                    _csv_cell(r["labeler"]),
                    r["old_hours"],
                    r["old_hourly_rate"],
                    r["old_pay"],
                    r["new_hours"],
                    r["new_hourly_rate"],
                    r["new_pay"],
                    r["pay_change"],
                    _csv_cell(r["reason"]),
                    _csv_cell(r["actor"]),
                    r["at"],
                    _csv_cell(r["entry_standing"]),
                    median_text,
                ]
            )
        return out.getvalue().encode()
