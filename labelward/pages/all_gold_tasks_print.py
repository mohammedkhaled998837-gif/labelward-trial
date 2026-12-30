"""Printable gold tasks register across batches and CSV.

Both read the same store.list_gold rows each batch's gold screen
and per-batch gold tasks register list, newest batch first and
gold order inside a batch, so the paper register cannot disagree
with the screens. The per-batch sheet covers one batch each and
the gold-decisions register is the event trace, so the gold
tasks themselves otherwise have no one paper list across the
whole operation. This is the lead's sheet: expected answers
print as they do on the gold screen, and labelers never see it.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_gold import GoldRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_gold_tasks_per_batch(
    batch_counts: Sequence[tuple[str, int]],
) -> Fraction | None:
    """Median gold-task count per batch named in the register:
    each such batch weighted equally; the middle count, or the
    mean of the two middle counts for an even batch count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A batch with no gold task is not in
    the register and is not invented as a zero; with no gold
    task at all the median is undefined, never 0. No typical
    gold-task count is imposed."""
    counts = sorted(count for _, count in batch_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_gold_tasks_per_batch_text(
    entries: Sequence[tuple[str, GoldRow]],
) -> str:
    median = median_gold_tasks_per_batch(
        list(Counter(name for name, _ in entries).items())
    )
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_answered_per_gold_task(
    answered_counts: Sequence[int],
) -> Fraction | None:
    """Median answered count per gold task named in the register
    across batches: each such gold task weighted equally; the
    middle count, or the mean of the two middle counts for an
    even task count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Every gold task in
    the register counts, active or withdrawn; a gold task
    nobody answered counts its recorded zero. With no gold task
    at all the median is undefined, never 0. No typical answered
    count is imposed."""
    counts = sorted(answered_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_all_answered_per_gold_task_text(
    entries: Sequence[tuple[str, GoldRow]],
) -> str:
    median = median_all_answered_per_gold_task(
        [gold["answered"] for _, gold in entries]
    )
    return "undefined" if median is None else f"{float(median):.2f}"


class AllGoldTasksPrintStore4068(Protocol):
    def list_batches(self) -> list[BatchRow]: ...

    def list_gold(self, batch_id: int) -> list[GoldRow]: ...


class AllGoldTasksPrintPagesMixin4068:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllGoldTasksPrintStore4068: ...

    def _all_gold_tasks_register4068(
        self,
    ) -> list[tuple[str, GoldRow]]:
        entries: list[tuple[str, GoldRow]] = []
        for batch in self.store.list_batches():
            for gold in self.store.list_gold(batch["id"]):
                entries.append((batch["name"], gold))
        return entries

    def all_gold_tasks_print_page4068(self) -> bytes:
        """Every gold task as a clean printed sheet: newest batch
        first, gold order inside a batch, withdrawn named; no
        form. Printing it changes no gold task."""
        entries = self._all_gold_tasks_register4068()
        batches = sorted({name for name, _ in entries})
        active = sum(1 for _, g in entries if g["status"] == "active")
        counts_line = (
            f"Gold tasks {len(entries)}. Batches {len(batches)}. "
            f"Active {active}. Withdrawn {len(entries) - active}. "
            f"Assigned {sum(g['assigned'] for _, g in entries)}. "
            f"Answered {sum(g['answered'] for _, g in entries)}. "
            f"Correct {sum(g['correct'] for _, g in entries)}. "
            f"Median gold tasks per batch: "
            f"{_median_gold_tasks_per_batch_text(entries)}. "
            f"Median answered per gold task across batches: "
            f"{_median_all_answered_per_gold_task_text(entries)}."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(name)}</td>'
                f'<td dir="auto">{esc(g["external_id"])}</td>'
                f'<td dir="auto">{esc(g["text"] or "")}</td>'
                f'<td dir="auto">{esc(g["expected_label"])}</td>'
                f"<td>{esc(g['status'])}</td>"
                f"<td>{g['correct']}/{g['answered']} of "
                f"{g['assigned']}</td></tr>"
                for name, g in entries
            )
            or '<tr><td colspan="6">No gold task has been '
            "recorded in any batch.</td></tr>"
        )
        body = (
            print_head("Printable gold tasks across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/all-gold-tasks.csv">Download gold tasks
across batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold tasks across batches</h1>
<p>{counts_line} The median is
the middle gold-task count per batch named in this register,
each such batch weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a batch with no gold task is not invented as a zero,
and no typical gold-task count is imposed. Beside it, the
median answered per gold task across batches is the middle
answered count per gold task named in this register, active or
withdrawn, each such gold task weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1); a gold task nobody
answered counts its recorded zero, and no typical answered
count is imposed. Each entry
names the batch as recorded now, the gold task, its text, the
expected answer, its status with withdrawn ones named, and
correct / answered of assigned, newest batch first, read now;
expected answers are for the lead, gold never enters agreement,
quality or delivery counts, and printing this register changes
nothing.</p>
<table><tr><th>Batch</th><th>Task</th><th>Text</th>
<th>Expected</th><th>Status</th>
<th>Correct/answered of assigned</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_gold_tasks_csv4068(self) -> str:
        """One row per gold task, same rows as the sheet."""
        entries = self._all_gold_tasks_register4068()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "task",
                "text",
                "expected",
                "status",
                "assigned",
                "answered",
                "correct",
                "median_gold_tasks_per_batch",
                "median_all_answered_per_gold_task",
            ]
        )
        median_text = _median_gold_tasks_per_batch_text(entries)
        answered_median_text = _median_all_answered_per_gold_task_text(entries)
        for name, gold in entries:
            writer.writerow(
                [
                    _csv_cell(name),
                    _csv_cell(gold["external_id"]),
                    _csv_cell(gold["text"] or ""),
                    _csv_cell(gold["expected_label"]),
                    _csv_cell(gold["status"]),
                    gold["assigned"],
                    gold["answered"],
                    gold["correct"],
                    median_text,
                    answered_median_text,
                ]
            )
        return out.getvalue()
