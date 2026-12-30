"""Printable month corrections register (Month screen).

Both read the same store.month(start, end) corrections and
then/now totals as the Month screen's "Corrections to delivered
finals" section, so the paper register cannot disagree with the
screen; the printable month sheet and month CSV carry totals,
batch and labeler rows, not this register. No period is assumed:
store.month refuses a missing period by name.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import Annotation, _csv_cell
from ..store_periods_month_types import MonthCorrectionRow
from ..store_periods_month_types import MonthRow as Month
from .common import PagesShellContract, csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import CORRECTION_CSV_FIELDS, correction_csv_cells


def median_month_corrections_per_actor(
    corrections: Sequence[MonthCorrectionRow],
) -> Fraction | None:
    """Median recorded correction count per named actor in the
    chosen period: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). Current and withdrawn rows all
    count as recorded corrections. A correction with no recorded
    actor stays outside rather than being invented as a named
    actor, and an actor with no correction in the period is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical correction count is invented."""
    counts = sorted(
        Counter(
            c["corrected_by"].strip() for c in corrections if c["corrected_by"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_month_corrections_per_actor_text(
    corrections: Sequence[MonthCorrectionRow],
) -> str:
    median = median_month_corrections_per_actor(corrections)
    return "undefined" if median is None else f"{float(median):.2f}"


class MonthCorrectionsPrintStore(Protocol):
    def month(self, start: str | None, end: str | None) -> Month: ...


class MonthCorrectionsPrintPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> MonthCorrectionsPrintStore: ...

    def _correction_label(
        self, label: str | None, annotations: Sequence[Annotation]
    ) -> str:
        return label or self._boxes_text(annotations)

    def month_corrections_print_page(self, start: str = "", end: str = "") -> bytes:
        """The period's corrections as a clean printed sheet:
        then -> now delta per final label and every correction,
        withdrawn named with who and why, no form."""
        month = self.store.month(start, end)
        corrections = month["corrections"]
        current = sum(1 for c in corrections if c["status"] == "current")
        withdrawn = sum(1 for c in corrections if c["status"] == "withdrawn")
        median_text = median_month_corrections_per_actor_text(corrections)
        totals = month["totals"]
        delta = ", ".join(
            f"{esc(label)} "
            f"{month['totals_then']['per_label_final'].get(label, 0)}"
            f" -&gt; {count} "
            f"({month['totals_delta']['per_label_final'].get(label, 0):+d})"
            for label, count in sorted(totals["per_label_final"].items())
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(c["batch_name"])}</td>'
                f'<td dir="auto">{esc(c["external_id"])}</td>'
                "<td>"
                + esc(
                    self._correction_label(
                        c["previous_label"], c["previous_annotations"]
                    )
                )
                + f" ({esc(c['previous_provenance'] or '')})</td>"
                "<td>"
                + esc(self._correction_label(c["new_label"], c["new_annotations"]))
                + "</td>"
                f"<td>{c['previous_version_no']} -&gt; {c['version_no']}</td>"
                f"<td>{esc(c['status'])}"
                + (
                    f" by {esc(c['withdrawn_by'] or '')}: "
                    f"{esc(c['withdraw_reason'] or '')}"
                    if c["status"] == "withdrawn"
                    else ""
                )
                + "</td>"
                f'<td dir="auto">{esc(c["corrected_by"])}</td>'
                f'<td dir="auto">{esc(c["new_fact"])}</td>'
                f'<td dir="auto">{esc(c["reason"])}</td></tr>'
                for c in corrections
            )
            or '<tr><td colspan="9">No delivered final was corrected.</td></tr>'
        )
        body = (
            print_head(
                f"Printable month corrections {esc(start)} to {esc(end)}", "56rem"
            )
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/corrections.csv?start={esc(start)}&amp;end={esc(end)}">
Download month corrections as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month corrections — {esc(start)} to {esc(end)}</h1>
<p>Corrections {len(corrections)}. current {current}.
withdrawn {withdrawn}.
Median month corrections per actor: {median_text}
(the middle recorded correction count per named actor in this
period, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical correction count imposed).
Then -&gt; now (delta) for final labels: {delta or "none"}.
Old reports are never silently restated; withdrawn corrections
stay named below and stay out of the delta. Printing this
register records and clears nothing.</p>
<table><tr><th>Batch</th><th>Task</th><th>Previous final</th>
<th>New final</th><th>Delivery version</th><th>Status</th>
<th>Corrected by</th><th>New fact</th><th>Reason</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_corrections_csv(self, start: str = "", end: str = "") -> str:
        """One row per correction, same rows as the sheet, period
        dates on every row."""
        month = self.store.month(start, end)
        median_text = median_month_corrections_per_actor_text(month["corrections"])
        return csv_text(
            [
                "start",
                "end",
                "batch_name",
                *CORRECTION_CSV_FIELDS,
                "withdrawn_by",
                "withdraw_reason",
                "median_month_corrections_per_actor",
            ],
            (
                [
                    start,
                    end,
                    _csv_cell(c["batch_name"]),
                    *correction_csv_cells(
                        c,
                        self._correction_label(
                            c["previous_label"], c["previous_annotations"]
                        ),
                        self._correction_label(c["new_label"], c["new_annotations"]),
                        c["status"],
                    ),
                    _csv_cell(c["withdrawn_by"] or ""),
                    _csv_cell(c["withdraw_reason"] or ""),
                    median_text,
                ]
                for c in month["corrections"]
            ),
        )
