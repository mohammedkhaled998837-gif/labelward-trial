"""Printable deleted batches register and CSV (home screen).

Both read the same recorded batch_deleted events that reversing an
import writes, newest first, so the paper register cannot disagree
with the record; the batches sheet lists live batches only, and a
deleted batch's own event log is gone with it.
"""

import csv
import io
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_types import EventRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_deleted_batches_per_recorded_detail(
    deleted: list[EventRow],
) -> Fraction | None:
    """Median deletion count per distinct recorded detail in the
    register: the middle count, or the mean of the two middle
    counts for an even number of details (NIST/SEMATECH e-Handbook
    1.3.5.1), as an exact Fraction. Each recorded detail is
    weighted equally; a standing batch is outside the register
    and invents no zero, a deletion with no recorded detail is
    excluded, and with no recorded detail at all the median is
    undefined, never 0. No typical deletion count is set."""
    counts = sorted(
        Counter(detail for event in deleted if (detail := event["detail"])).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_deleted_batches_text(deleted: list[EventRow]) -> str:
    median = median_deleted_batches_per_recorded_detail(deleted)
    if median is None:
        return "undefined"
    return format(Decimal(median.numerator) / Decimal(median.denominator), ".2f")


class DeletedBatchesPrintStore(Protocol):
    def list_deleted_batches(self) -> list[EventRow]: ...


class DeletedBatchesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> DeletedBatchesPrintStore: ...

    def deleted_batches_print_page(self) -> bytes:
        """Every reversed import as a clean printed register:
        newest first, no form. Printing it deletes nothing."""
        deleted = self.store.list_deleted_batches()
        rows = (
            "".join(
                f"<tr><td>{event['id']}</td>"
                f'<td dir="auto">{esc(event["detail"] or "")}</td>'
                f'<td dir="auto">{esc(event["actor"] or "not recorded")}</td>'
                f"<td>{esc(event['created_at'])}</td></tr>"
                for event in deleted
            )
            or '<tr><td colspan="4">No batch has been deleted yet.</td></tr>'
        )
        body = (
            print_head("Printable deleted batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/batches/deleted.csv">Download deleted batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable deleted batches</h1>
<p>Deleted batches {len(deleted)}.
Median deleted batches per recorded detail: {median_deleted_batches_text(deleted)}
(the middle deletion count per distinct recorded detail in the
register, or the mean of the two middle counts; each recorded
detail weighted equally; a standing batch stays outside and
invents no zero, a deletion with no recorded detail is excluded,
and with no recorded detail it is undefined, never 0; median
definition: NIST/SEMATECH e-Handbook 1.3.5.1). No typical
deletion count is set.
Every import reversed by deleting its batch, newest first, from
the same recorded events; printing it deletes nothing, and who
deleted a batch is named not recorded when none was written.</p>
<table><tr><th>Event</th><th>Recorded detail</th><th>By</th>
<th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def deleted_batches_csv(self) -> str:
        """The same register as CSV, newest first."""
        deleted = self.store.list_deleted_batches()
        median = median_deleted_batches_per_recorded_detail(deleted)
        median_cell = (
            ""
            if median is None
            else format(
                Decimal(median.numerator) / Decimal(median.denominator),
                ".2f",
            )
        )
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "event",
                "detail",
                "by",
                "when",
                "median_deleted_batches_per_recorded_detail",
            ]
        )
        for event in deleted:
            writer.writerow(
                [
                    event["id"],
                    _csv_cell(event["detail"] or ""),
                    _csv_cell(event["actor"] or ""),
                    event["created_at"],
                    median_cell,
                ]
            )
        return out.getvalue()
