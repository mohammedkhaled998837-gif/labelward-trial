"""Printable remaining-work register across batches and CSV.

Both read the same per-batch capacity_remaining counts the
Completion forecast screen reads (pending / rework / remaining
per labeler, plus unassigned tasks and open disagreements), so
the paper register cannot disagree with that screen. The
forecast sheet covers one batch and needs declared daily rates;
this register assumes no rate and no start date, it only lists
what is left everywhere right now.
"""

import csv
import io
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol, TypedDict

from ..store_batches_types import BatchRow
from ..store_capacity import CapacityRemaining
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class RemainingWorkRow4061(TypedDict):
    batch_name: str
    labeler_name: str
    pending: int
    rework: int
    remaining: int
    batch_remaining: int
    unassigned: int
    open_disagreements: int


def median_remaining_per_batch(
    batch_remaining: Sequence[int],
) -> Fraction | None:
    """Median assigned remaining work per batch: each batch's
    printed ``batch_remaining`` count (assigned pending + rework,
    gold and excluded tasks out) weighted equally and counted
    once; the middle count, or the mean of the two middle counts
    for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location).
    Unassigned tasks and open disagreements stay separate and do
    not enter the median. A batch with no assigned remaining
    work counts as a real zero; with no batch at all the median
    is undefined, never 0. No typical remaining count is
    invented."""
    counts = sorted(batch_remaining)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_remaining_per_batch_text(
    batch_remaining: Sequence[int],
) -> str:
    median = median_remaining_per_batch(batch_remaining)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_remaining_per_labeler(
    labeler_totals: Sequence[tuple[int, int]],
) -> Fraction | None:
    """Median assigned remaining work per labeler across
    batches: each labeler with remaining work (pending +
    rework, gold and excluded tasks out) in any batch carries
    their total across batches, weighted equally; the middle
    total, or the mean of the two middle totals for an even
    labeler count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A labeler with no
    remaining work anywhere is not invented as a zero; with no
    such labeler the median is undefined, never 0. Unassigned
    tasks and open disagreements stay separate. No typical
    remaining count is invented."""
    counts = sorted(total for _, total in labeler_totals)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_remaining_per_labeler_text(
    labeler_totals: Mapping[int, int],
) -> str:
    median = median_all_remaining_per_labeler(list(labeler_totals.items()))
    return "undefined" if median is None else f"{float(median):.2f}"


class AllRemainingWorkPrintStore4061(Protocol):
    def list_batches(self) -> list[BatchRow]: ...

    def capacity_remaining(self, batch_id: int) -> CapacityRemaining: ...


class AllRemainingWorkPrintPagesMixin4061:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllRemainingWorkPrintStore4061: ...

    def _all_remaining_work_register4061(
        self,
    ) -> tuple[int, list[RemainingWorkRow4061], int, int, list[int], dict[int, int]]:
        batches = self.store.list_batches()
        rows: list[RemainingWorkRow4061] = []
        batch_remaining: list[int] = []
        labeler_totals: dict[int, int] = {}
        unassigned_total = 0
        disagreements_total = 0
        for batch in batches:
            report = self.store.capacity_remaining(batch["id"])
            batch_remaining.append(report["total_remaining"])
            unassigned_total += report["unassigned"]
            disagreements_total += report["open_disagreements"]
            if not report["rows"]:
                rows.append(
                    {
                        "batch_name": batch["name"],
                        "labeler_name": "",
                        "pending": 0,
                        "rework": 0,
                        "remaining": 0,
                        "batch_remaining": report["total_remaining"],
                        "unassigned": report["unassigned"],
                        "open_disagreements": report["open_disagreements"],
                    }
                )
            for row in report["rows"]:
                labeler_totals[row["labeler_id"]] = (
                    labeler_totals.get(row["labeler_id"], 0) + row["remaining"]
                )
                rows.append(
                    {
                        "batch_name": batch["name"],
                        "labeler_name": row["labeler_name"],
                        "pending": row["pending"],
                        "rework": row["rework"],
                        "remaining": row["remaining"],
                        "batch_remaining": report["total_remaining"],
                        "unassigned": report["unassigned"],
                        "open_disagreements": report["open_disagreements"],
                    }
                )
        return (
            len(batches),
            rows,
            unassigned_total,
            disagreements_total,
            batch_remaining,
            labeler_totals,
        )

    def all_remaining_work_print_page4061(self) -> bytes:
        """Remaining work in every batch as a clean printed sheet:
        the same counts the forecast screen reads; no form.
        Printing it assigns and submits nothing."""
        (
            batch_count,
            entries,
            unassigned,
            disagreements,
            batch_remaining,
            labeler_totals,
        ) = self._all_remaining_work_register4061()
        median_text = median_remaining_per_batch_text(batch_remaining)
        median_labeler_text = median_all_remaining_per_labeler_text(labeler_totals)
        pending = sum(e["pending"] for e in entries)
        rework = sum(e["rework"] for e in entries)
        remaining = sum(e["remaining"] for e in entries)
        counts_line = (
            f"Batches {batch_count} · Remaining {remaining} = "
            f"Pending {pending} + Rework {rework} · "
            f"Unassigned {unassigned} · "
            f"Open disagreements {disagreements}."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
                f'<td dir="auto">{esc(e["labeler_name"] or "—")}</td>'
                f"<td>{e['pending']}</td><td>{e['rework']}</td>"
                f"<td>{e['remaining']}</td>"
                f"<td>{e['batch_remaining']}</td>"
                f"<td>{e['unassigned']}</td>"
                f"<td>{e['open_disagreements']}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="8">No batch has been recorded.</td></tr>'
        )
        body = (
            print_head("Printable remaining work across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/remaining-work.csv">Download remaining work as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable remaining work across batches</h1>
<p>{counts_line} Median remaining per batch: {median_text}
(the middle assigned pending + rework count per batch, each
batch weighted equally and counted once; unassigned tasks and
open disagreements stay separate; NIST/SEMATECH e-Handbook
1.3.5.1, no typical remaining count imposed).
Median remaining across batches per labeler: {median_labeler_text}
(the middle total assigned
pending + rework count per labeler with remaining work in any
batch, each such labeler weighted equally; a labeler with no
remaining work anywhere is not invented as a zero, and with no
such labeler it is undefined). Each row names
the batch as recorded now and a labeler with work left there,
read now from the same counts the Completion forecast screen
reads; a batch with no labeler work left still gets its zero
row. No daily rate and no start date is assumed, and printing
it assigns and submits nothing.</p>
<table><tr><th>Batch</th><th>Labeler</th><th>Pending</th>
<th>Rework</th><th>Remaining</th><th>Batch remaining</th>
<th>Unassigned</th><th>Open disagreements</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_remaining_work_csv4061(self) -> str:
        """One row per register row, same rows as the sheet."""
        _, entries, _, _, batch_remaining, labeler_totals = (
            self._all_remaining_work_register4061()
        )
        median_text = median_remaining_per_batch_text(batch_remaining)
        median_labeler_text = median_all_remaining_per_labeler_text(labeler_totals)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "labeler",
                "pending",
                "rework",
                "remaining",
                "batch_remaining",
                "unassigned",
                "open_disagreements",
                "median_remaining_per_batch",
                "median_all_remaining_per_labeler",
            ]
        )
        for entry in entries:
            writer.writerow(
                [
                    _csv_cell(entry["batch_name"]),
                    _csv_cell(entry["labeler_name"]),
                    entry["pending"],
                    entry["rework"],
                    entry["remaining"],
                    entry["batch_remaining"],
                    entry["unassigned"],
                    entry["open_disagreements"],
                    median_text,
                    median_labeler_text,
                ]
            )
        return out.getvalue()
