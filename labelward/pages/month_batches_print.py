"""Printable month batches sheet and CSV (Month screen).

Both read the same store.month(start, end) batch rows and totals
as the Month screen's batch table, so the paper rows cannot
disagree with the screen; month corrections and month projects
already print as their own sheets. No period is assumed:
store.month refuses a missing period by name. The median
unlabeled per batch beside the batch count is the middle batch
unlabeled count in the period (the mean of the two middle
counts for an even batch count), each batch weighted equally
including one holding none, after the NIST/SEMATECH e-Handbook
of Statistical Methods, 1.3.5.1 Measures of Location; undefined
with no batch in the period, never 0, and no typical unlabeled
count is set. `median_batch_unlabeled` rides on every CSV row.
Beside it, the median excluded per batch is the middle batch
excluded count in the period (the mean of the two middle
counts for an even batch count), each batch weighted equally
including one holding none, after the same 1.3.5.1; undefined
with no batch in the period, never 0, and no typical excluded
count is set. `median_month_excluded_per_batch` rides on
every CSV row as the last column. The per-batch delivery count
is delivery versions, not delivery files (one version can hold
several files), so the sheet header and CSV column say
"Delivery versions" / `delivery_versions`; the store key
`delivery_versions` and the number are unchanged.
"""

import io
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_of_counts
from ..number_text import exact_decimal_text
from ..store_common import _csv_cell
from ..store_periods_month_types import MonthRow as Month
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_month_excluded_per_batch(counts: list[int]) -> Fraction | None:
    """Middle excluded count among the period's batches, exact.

    Each batch in the period counts once with equal weight,
    including one holding no excluded task at its recorded
    zero; the mean of the two middle counts for an even batch
    count, after the NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location. No batch in the
    period is undefined, never 0, and no typical excluded
    count is set.
    """
    return median_of_counts(counts)


def _median_month_excluded_text(counts: list[int]) -> str:
    median = median_month_excluded_per_batch(counts)
    return median_count_text(median)


class MonthBatchesPrintStore(Protocol):
    def month(self, start: str | None, end: str | None) -> Month: ...


class MonthBatchesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> MonthBatchesPrintStore: ...

    def month_batches_print_page(self, start: str = "", end: str = "") -> bytes:
        """The period's batch rows as a clean printed sheet: one
        row per batch created in the period, no form."""
        month = self.store.month(start, end)
        batches = month["batches"]
        unlabeled_text = (
            "undefined"
            if month["median_batch_unlabeled"] is None
            else f"{month['median_batch_unlabeled']:.2f}"
        )
        excluded_text = _median_month_excluded_text([b["excluded"] for b in batches])
        totals = month["totals"]
        reconcile = (
            f"Imported {totals['imported']} = delivered "
            f"{totals['delivered']} + ready {totals['ready']} "
            f"+ excluded {totals['excluded']} "
            f"+ unlabeled {totals['unlabeled']}."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(b["name"])}</td>'
                f"<td>{esc(b['task_type'])}</td><td>{b['imported']}</td>"
                f"<td>{b['delivered']}</td><td>{b['ready']}</td><td>{b['excluded']}</td>"
                f"<td>{b['unlabeled']}</td><td>{b['final_total']}</td>"
                f"<td>{b['delivery_versions']}</td>"
                f"<td>{b['rework_sent_back']} sent, "
                f"{b['rework_reworked']} reworked, "
                f"{b['rework_still_open']} open</td></tr>"
                for b in batches
            )
            or '<tr><td colspan="10">No batches created in this period.</td></tr>'
        )
        body = (
            print_head(f"Printable month batches {esc(start)} to {esc(end)}", "56rem")
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/batches.csv?start={esc(start)}&amp;end={esc(end)}">
Download month batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month batches — {esc(start)} to {esc(end)}</h1>
<p>Batches {len(batches)}.
Median unlabeled per batch: {unlabeled_text} (the middle batch
unlabeled count, the mean of
the two middle counts for an even batch count, each batch
weighted equally including one holding none, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; undefined with no batch in the period,
and no typical unlabeled count is set).
Median excluded per batch: {excluded_text} (the middle batch
excluded count, the mean of the two middle counts for an even
batch count, each batch weighted equally including one
holding none, after the same 1.3.5.1; undefined with no
batch in the period, and no typical excluded count is set).
A batch belongs to the period by its
creation date. {reconcile} Totals are the sum of the batch rows, so
the month reconciles with the batches. Printing these rows
records and clears nothing.</p>
<table><tr><th>Batch</th><th>Type</th><th>Imported</th>
<th>Delivered</th><th>Ready</th><th>Excluded</th><th>Unlabeled</th><th>Finals</th>
<th>Delivery versions</th><th>Send-backs</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_batches_csv(self, start: str = "", end: str = "") -> str:
        """One row per batch, same rows as the sheet, period dates
        on every row."""
        month = self.store.month(start, end)
        unlabeled_text = (
            ""
            if month["median_batch_unlabeled"] is None
            else f"{month['median_batch_unlabeled']:.2f}"
        )
        excluded_median = median_month_excluded_per_batch(
            [b["excluded"] for b in month["batches"]]
        )
        excluded_text = (
            "" if excluded_median is None else exact_decimal_text(excluded_median)
        )
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "start",
                "end",
                "batch",
                "type",
                "imported",
                "delivered",
                "ready",
                "excluded",
                "unlabeled",
                "finals",
                "delivery_versions",
                "send_backs_sent",
                "send_backs_reworked",
                "send_backs_open",
                "median_batch_unlabeled",
                "median_month_excluded_per_batch",
            ]
        )
        for b in month["batches"]:
            writer.writerow(
                [
                    start,
                    end,
                    _csv_cell(b["name"]),
                    _csv_cell(b["task_type"]),
                    b["imported"],
                    b["delivered"],
                    b["ready"],
                    b["excluded"],
                    b["unlabeled"],
                    b["final_total"],
                    b["delivery_versions"],
                    b["rework_sent_back"],
                    b["rework_reworked"],
                    b["rework_still_open"],
                    unlabeled_text,
                    excluded_text,
                ]
            )
        return out.getvalue()
