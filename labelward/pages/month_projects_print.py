"""Printable month project split sheet and CSV (Month screen).

Both read the same store.month(start, end) project_split rows as
the Month screen's Projects section, so the paper split cannot
disagree with the screen; the printable month sheet and month CSV
carry totals, batch and labeler rows, not this split. No period
is assumed: store.month refuses a missing period by name.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell, csv_text
from ..store_periods_month_types import MonthRow as Month
from ..store_periods_split import SPLIT_NUMERIC_KEYS, SplitRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import project_split_rows


def median_month_imported_per_project(
    split: Sequence[SplitRow],
) -> Fraction | None:
    """Median imported task count per named project in the
    chosen period's split: each such project weighted equally;
    the middle count, or the mean of the two middle counts for
    an even project count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). The
    Unassigned and Total rows stay outside the median, a named
    project with no batch in the period is not invented as a
    zero, and with no named project at all the median is
    undefined, never 0. No typical imported count is invented."""
    counts = sorted(
        r["imported"] for r in split if r["project"] not in ("Unassigned", "Total")
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_month_imported_per_project_text(
    split: Sequence[SplitRow],
) -> str:
    median = median_month_imported_per_project(split)
    return "undefined" if median is None else f"{float(median):.2f}"


class MonthProjectsPrintStore(Protocol):
    def month(self, start: str | None, end: str | None) -> Month: ...


class MonthProjectsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> MonthProjectsPrintStore: ...

    def month_projects_print_page(self, start: str = "", end: str = "") -> bytes:
        """The period's project split as a clean printed sheet:
        one row per project plus Unassigned and Total, no form."""
        month = self.store.month(start, end)
        split = month["project_split"]
        projects = sum(1 for r in split if r["project"] != "Total")
        median_text = median_month_imported_per_project_text(split)
        rows = project_split_rows(split, dir_auto=True)
        body = (
            print_head(f"Printable month projects {esc(start)} to {esc(end)}", "56rem")
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/projects.csv?start={esc(start)}&amp;end={esc(end)}">
Download month projects as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month projects — {esc(start)} to {esc(end)}</h1>
<p>Projects {projects}. Median imported tasks per named project: {median_text}
(the middle imported task count per named project in this
period, each such project weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, the Unassigned and Total rows stay outside
the median, a named project with no batch in the period is not
invented as a zero, and no typical imported count is imposed).
Project grouping is your named answer at
import; No project counts as Unassigned. Rows plus Unassigned sum
to Total exactly. Detection delivered is a count, never pooled
into agreement. Printing this split records and clears nothing.</p>
<table><tr><th>Project</th><th>Imported</th><th>Delivered</th>
<th>Excluded</th><th>Unlabeled</th><th>Detection delivered</th>
<th>Classification finals</th><th>Final labels</th>
<th>Agreed original</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_projects_csv(self, start: str = "", end: str = "") -> str:
        """One row per project split row, same rows as the sheet,
        period dates on every row."""
        month = self.store.month(start, end)
        median_text = median_month_imported_per_project_text(month["project_split"])
        return csv_text(
            [
                "start",
                "end",
                "project",
                *SPLIT_NUMERIC_KEYS[:9],
                "final_labels",
                "agreed_original",
                "compared_original",
                "agreement_note",
                "median_month_imported_per_project",
            ],
            (
                [
                    start,
                    end,
                    _csv_cell(r["project"]),
                    *(r[key] for key in SPLIT_NUMERIC_KEYS[:9]),
                    _csv_cell(
                        ", ".join(
                            f"{k} {v}" for k, v in sorted(r["per_label_final"].items())
                        )
                        or "none"
                    ),
                    r["agreed_original"],
                    r["compared_original"],
                    _csv_cell(r.get("agreement_note") or ""),
                    median_text,
                ]
                for r in month["project_split"]
            ),
        )
