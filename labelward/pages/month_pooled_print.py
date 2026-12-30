"""Printable month pooled-agreement sheet and CSV (Month screen).

Both read the same store.month(start, end) pooled and
pooled_original rows as the Month screen's pooled agreement
section, so the paper numbers cannot disagree with the screen; the
printable month sheet carries the pooled block inside the whole
month, not as its own sheet or CSV. When the period's batches do
not share one label set the store does not pool, and the sheet and
CSV name that with the store's own note instead of inventing a
number. No period is assumed: store.month refuses a missing
period by name. The median compared tasks per pair beside the
pair count is the middle pair compared count in each answer
set (the mean of the two middle counts for an even pair
count), each pair weighted equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location; undefined with no pair in that answer set, never 0,
and no typical compared count is set.
`median_month_pooled_compared_per_pair` rides on every CSV
row, carrying that row's answer-set median.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_periods_month_types import AgreementSummaryRow
from ..store_periods_month_types import MonthRow as Month
from ..store_quality_agreement import PairwiseRow
from .common import esc, measure
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_month_pooled_compared_per_pair(
    pairwise: Sequence[PairwiseRow],
) -> Fraction | None:
    """Median compared task count per labeler pair in one pooled
    answer set: each pair weighted equally; the middle count, or
    the mean of the two middle counts for an even pair count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A pair with no compared task is not
    in the register and is not invented as a zero, and with no
    pair at all the median is undefined, never 0. No typical
    compared count is invented."""
    counts = sorted(pair["compared"] for pair in pairwise)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_month_pooled_compared_per_pair_text(
    agreement: AgreementSummaryRow | None,
) -> str:
    median = (
        None
        if agreement is None
        else median_month_pooled_compared_per_pair(agreement["pairwise"])
    )
    return "undefined" if median is None else f"{float(median):.2f}"


class MonthPooledPrintStore(Protocol):
    def month(self, start: str | None, end: str | None) -> Month: ...


class MonthPooledPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> MonthPooledPrintStore: ...

        # Provided by BatchesQualityPagesMixin in the App MRO, the
        # same renderer the Month screen pooled section uses.
        def _agreement_html(
            self, title: str, agreement: AgreementSummaryRow
        ) -> str: ...

    def month_pooled_print_page(self, start: str = "", end: str = "") -> bytes:
        """The period's pooled agreement as a clean printed sheet:
        original and current answers, no form."""
        month = self.store.month(start, end)
        pooled = month["pooled"]
        pooled_original = month["pooled_original"]
        pairs = len(pooled["pairwise"]) if pooled is not None else 0
        note_html = ""
        if month["pooled_note"]:
            note_html = f"<p>{esc(month['pooled_note'])}</p>"
        if pooled is not None and pooled_original is not None:
            blocks = self._agreement_html(
                "Pooled agreement — original answers", pooled_original
            ) + self._agreement_html("Pooled agreement — current answers", pooled)
        else:
            blocks = (
                "<p>Label agreement is not pooled for this period; "
                "the per-batch numbers on the Month screen stand.</p>"
            )
        body = (
            print_head(
                f"Printable month pooled agreement {esc(start)} to {esc(end)}", "56rem"
            )
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/pooled.csv?start={esc(start)}&amp;end={esc(end)}">
Download month pooled agreement as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month pooled agreement — {esc(start)} to {esc(end)}</h1>
<p>Pairs {pairs}. Median compared tasks per pair (original answers): {
                median_month_pooled_compared_per_pair_text(pooled_original)
            }
Median compared tasks per pair (current answers): {
                median_month_pooled_compared_per_pair_text(pooled)
            }
(the middle compared task count per labeler pair in each
answer set, each pair weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, a pair with no compared task is not
invented as a zero, and no typical compared count is imposed).
Pooled over the period's classification batches
that share one label set, original answers and current answers
alike; detection batches are counted and named, never pooled into
label agreement. Printing this sheet records and clears
nothing.</p>
{note_html}
{blocks}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_pooled_csv(self, start: str = "", end: str = "") -> str:
        """One row per labeler pair per answer set, same rows as the
        sheet, period dates on every row. An answer set with no pair
        still gets its summary row, and a period that is not pooled
        gets one named row with the store's note."""
        month = self.store.month(start, end)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "start",
                "end",
                "answers",
                "double_finished",
                "raw_agreed",
                "raw_compared",
                "alpha",
                "labeler_a",
                "labeler_b",
                "agreed",
                "compared",
                "kappa",
                "confusion",
                "note",
                "median_month_pooled_compared_per_pair",
            ]
        )
        pooled = month["pooled"]
        pooled_original = month["pooled_original"]
        note = month["pooled_note"] or ""
        if pooled is None or pooled_original is None:
            writer.writerow(
                [
                    start,
                    end,
                    "not pooled",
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
                    _csv_cell(note),
                    "undefined",
                ]
            )
            return out.getvalue()
        for answers, agreement in (
            ("original", pooled_original),
            ("current", pooled),
        ):
            summary = [
                start,
                end,
                answers,
                agreement["double_finished"],
                agreement["raw_agreed"],
                agreement["raw_compared"],
                measure(agreement["alpha"], agreement["raw_compared"]),
            ]
            median_text = median_month_pooled_compared_per_pair_text(agreement)
            if not agreement["pairwise"]:
                writer.writerow(
                    summary + ["", "", "", "", "", "", _csv_cell(note), median_text]
                )
            for pair in agreement["pairwise"]:
                writer.writerow(
                    summary
                    + [
                        _csv_cell(pair["labeler_a"]),
                        _csv_cell(pair["labeler_b"]),
                        pair["agreed"],
                        pair["compared"],
                        measure(pair["kappa"], pair["compared"]),
                        _csv_cell(
                            ", ".join(
                                f"{c['a']} vs {c['b']} x{c['count']}"
                                for c in pair["confusion"]
                            )
                        ),
                        _csv_cell(note),
                        median_text,
                    ]
                )
        return out.getvalue()
