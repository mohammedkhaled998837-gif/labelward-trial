"""Printable month labelers sheet and CSV (Month screen).

Both read the same store.month(start, end) per_labeler rows as
the Month screen's Labelers section, so the paper rows cannot
disagree with the screen; corrections and projects already print
as their own sheets. No period is assumed: store.month refuses a
missing period by name.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_periods_month_types import MonthPersonRow, MonthRow
from .common import esc, rate
from .periods_month import _median_submitted_sentence
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_month_assignments_per_labeler(
    people: Sequence[MonthPersonRow],
) -> Fraction | None:
    """Median assignment count per labeler row in the period:
    each labeler named in the period rows weighted equally; the
    middle count, or the mean of the two middle counts for an
    even labeler count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A labeler row
    recorded with no assignments counts its recorded zero; a
    labeler with no row in the period is not invented as a
    zero, and with no labeler row at all the median is
    undefined, never 0. No typical assignment count is
    imposed."""
    counts = sorted(person["assignments"] for person in people)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_month_assignments_per_labeler_text(
    people: Sequence[MonthPersonRow],
) -> str:
    median = median_month_assignments_per_labeler(people)
    return "undefined" if median is None else f"{float(median):.2f}"


class MonthLabelersPrintStore(Protocol):
    def month(self, start: str | None, end: str | None) -> MonthRow: ...


def _standing(person: MonthPersonRow) -> str:
    if person["status"] == "left":
        return f"left {person['left_at']}: {person['left_reason']}"
    return person["status"]


class MonthLabelersPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> MonthLabelersPrintStore: ...

    def month_labelers_print_page(self, start: str = "", end: str = "") -> bytes:
        """The period's labeler rows as a clean printed sheet:
        one row per labeler, no form."""
        month = self.store.month(start, end)
        people = month["per_labeler"]
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(p["name"])}</td>'
                f"<td>{esc(_standing(p))}</td><td>{p['batches']}</td>"
                f"<td>{p['assignments']}</td><td>{p['submitted']}</td>"
                "<td>"
                + rate(p["matched_final_original"], p["compared_final_original"])
                + "</td>"
                f"<td>{rate(p['matched_final'], p['compared_final'])}</td>"
                f"<td>{p['cancelled']}</td>"
                f"<td>{p['rework_sent_back']} sent, "
                f"{p['rework_reworked']} reworked, "
                f"{p['rework_still_open']} open</td></tr>"
                for p in people
            )
            or '<tr><td colspan="9">No labeler worked in this period.</td></tr>'
        )
        body = (
            print_head(f"Printable month labelers {esc(start)} to {esc(end)}", "56rem")
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/labelers.csv?start={esc(start)}&amp;end={esc(end)}">
Download month labelers as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month labelers — {esc(start)} to {esc(end)}</h1>
<p>Labelers {len(people)}. {_median_submitted_sentence(month)}
Median month assignments per labeler: {
                median_month_assignments_per_labeler_text(people)
            }
(the middle assignment count per labeler named in the period
rows, each such labeler weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical assignment count imposed; a
labeler with no row in the period is not invented as a zero,
and with no labeler row at all it is undefined, never 0).
A batch belongs to the period by its
creation date. Match final counts answers against the final
label, original answers and current answers side by side; a
labeler who left stays named with the recorded left date and
reason. Printing these rows records and clears nothing.</p>
<table><tr><th>Labeler</th><th>Standing</th><th>Batches</th>
<th>Assignments</th><th>Submitted</th>
<th>Match final (original)</th><th>Match final (current)</th>
<th>Cancelled</th><th>Send-backs</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_labelers_csv(self, start: str = "", end: str = "") -> str:
        """One row per labeler, same rows as the sheet, period
        dates on every row."""
        month = self.store.month(start, end)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "start",
                "end",
                "labeler",
                "standing",
                "batches",
                "assignments",
                "submitted",
                "matched_final_original",
                "compared_final_original",
                "matched_final",
                "compared_final",
                "cancelled",
                "rework_sent_back",
                "rework_reworked",
                "rework_still_open",
                "median_submitted_per_labeler",
                "median_month_assignments_per_labeler",
            ]
        )
        submitted_median = month["median_submitted_per_labeler"]
        submitted_median_text = (
            "" if submitted_median is None else f"{submitted_median:.2f}"
        )
        assignments_median_text = median_month_assignments_per_labeler_text(
            month["per_labeler"]
        )
        for p in month["per_labeler"]:
            writer.writerow(
                [
                    start,
                    end,
                    _csv_cell(p["name"]),
                    _csv_cell(_standing(p)),
                    p["batches"],
                    p["assignments"],
                    p["submitted"],
                    p["matched_final_original"],
                    p["compared_final_original"],
                    p["matched_final"],
                    p["compared_final"],
                    p["cancelled"],
                    p["rework_sent_back"],
                    p["rework_reworked"],
                    p["rework_still_open"],
                    submitted_median_text,
                    assignments_median_text,
                ]
            )
        return out.getvalue()
