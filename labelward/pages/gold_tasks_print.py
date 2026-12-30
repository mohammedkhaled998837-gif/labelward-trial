"""Printable gold tasks register sheet and CSV (gold screen).

Both read the same store.list_gold rows the gold screen's Gold
tasks section lists, so the paper register cannot disagree with
the screen; the printable gold report carries scores, hardest
active tasks and coverage, so a withdrawn gold task is only
counted there and is listed here with its status. This is the
lead's sheet: expected answers print as they do on the screen,
and labelers never see it.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_gold import GoldRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_banner


def median_gold_answered_per_active_task(
    gold: Sequence[GoldRow],
) -> Fraction | None:
    """Median answered count per active gold task in this
    batch: each active gold task weighted equally; the middle
    answered count, or the mean of the two middle counts for
    an even active-task count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    withdrawn gold task stays listed and stays outside the
    median, an active gold task nobody answered counts its
    recorded zero, and with no active gold task at all the
    median is undefined, never 0. No typical answered count
    is imposed."""
    counts = sorted(g["answered"] for g in gold if g["status"] == "active")
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_correct_per_gold_task(
    correct_counts: Sequence[int],
) -> Fraction | None:
    """Median correct count per gold task named in the register
    for this batch: each such gold task weighted equally; the
    middle count, or the mean of the two middle counts for an
    even task count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Every gold task in
    the register counts, active or withdrawn; a gold task nobody
    answered correctly counts its recorded zero. With no gold
    task at all the median is undefined, never 0. No typical
    correct count is imposed."""
    counts = sorted(correct_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_answered_per_gold_task(
    answered_counts: Sequence[int],
) -> Fraction | None:
    """Median answered count per gold task in this batch's
    register: each such gold task weighted equally; the middle
    count, or the mean of the two middle counts for an even task
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). Every gold task in the
    register counts, active or withdrawn; a gold task nobody
    answered counts its recorded zero. With no gold task at all
    the median is undefined, never 0. No typical answered count
    is imposed."""
    counts = sorted(answered_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_assigned_per_gold_task(
    assigned_counts: Sequence[int],
) -> Fraction | None:
    """Median assigned count per gold task named in this batch's
    register: each such gold task weighted equally; the middle
    count, or the mean of the two middle counts for an even task
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). Every gold task in the
    register counts, active or withdrawn; a gold task assigned
    to nobody counts its recorded zero. With no gold task at all
    the median is undefined, never 0. No typical assigned count
    is imposed."""
    counts = sorted(assigned_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_gold_answered_per_active_task_text(
    gold: Sequence[GoldRow],
) -> str:
    median = median_gold_answered_per_active_task(gold)
    return "undefined" if median is None else f"{float(median):.2f}"


def _median_answered_per_gold_task_text(gold: Sequence[GoldRow]) -> str:
    median = median_answered_per_gold_task([g["answered"] for g in gold])
    return "undefined" if median is None else f"{float(median):.2f}"


def _median_correct_per_gold_task_text(gold: Sequence[GoldRow]) -> str:
    median = median_correct_per_gold_task([g["correct"] for g in gold])
    return "undefined" if median is None else f"{float(median):.2f}"


def _median_assigned_per_gold_task_text(gold: Sequence[GoldRow]) -> str:
    median = median_assigned_per_gold_task([g["assigned"] for g in gold])
    return "undefined" if median is None else f"{float(median):.2f}"


class GoldTasksPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_gold(self, batch_id: int) -> list[GoldRow]: ...


class GoldTasksPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> GoldTasksPrintStore: ...

    def _gold_register(self, batch_id: int) -> tuple[BatchRow, list[GoldRow]] | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        return batch, self.store.list_gold(batch_id)

    def gold_tasks_print_page(self, batch_id: int) -> bytes | None:
        """Every gold task as a clean printed sheet: expected
        answer, status and correct/answered of assigned, with
        withdrawn tasks named; no form. Printing it changes
        nothing."""
        register = self._gold_register(batch_id)
        if register is None:
            return None
        batch, gold = register
        active = sum(1 for g in gold if g["status"] == "active")
        assigned = sum(g["assigned"] for g in gold)
        answered = sum(g["answered"] for g in gold)
        correct = sum(g["correct"] for g in gold)
        counts = (
            f"Gold tasks {len(gold)}. Active {active}. "
            f"Withdrawn {len(gold) - active}. Assigned {assigned}. "
            f"Answered {answered}. Correct {correct}. "
            f"Median answered per gold task: "
            f"{_median_answered_per_gold_task_text(gold)}. "
            f"Median correct per gold task: "
            f"{_median_correct_per_gold_task_text(gold)}. "
            f"Median assigned per gold task: "
            f"{_median_assigned_per_gold_task_text(gold)} "
            "(the middle assigned count per gold task in this "
            "register, active or withdrawn, or the mean of the "
            "two middle counts for an even task count, each such "
            "gold task weighted equally; a gold task assigned to "
            "nobody counts its recorded zero, with no gold task "
            "at all it is undefined, never zero, and no typical "
            "assigned count is imposed). "
        )
        rows = (
            "".join(
                f"<tr><td>{esc(g['external_id'])}</td>"
                f'<td dir="auto">{esc(g["text"] or "")}</td>'
                f"<td>{esc(g['expected_label'])}</td>"
                f"<td>{esc(g['status'])}</td>"
                f"<td>{g['correct']}/{g['answered']} of "
                f"{g['assigned']}</td></tr>"
                for g in gold
            )
            or '<tr><td colspan="5">No gold tasks in this batch yet.</td></tr>'
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its gold tasks print as recorded",
        )
        body = (
            print_head(f"Printable gold tasks — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/gold">Back to gold
tasks</a>
<a href="/batch/{batch_id}/gold-tasks.csv">Download gold tasks
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold tasks — {esc(batch["name"])}</h1>
{archived}<p>{counts}Median answered per active gold task: {
                median_gold_answered_per_active_task_text(gold)
            }
(the middle answered count per active gold task in this
batch, each such task weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical answered count imposed).
The same gold tasks as the
gold screen, expected answers included for the lead; a withdrawn
task stays listed and stays out of every score. Gold never
enters agreement, quality or delivery counts, and printing this
register changes nothing.</p>
<table><tr><th>Id</th><th>Text</th><th>Expected</th><th>Status</th>
<th>Correct/answered of assigned</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def gold_tasks_csv(self, batch_id: int) -> str | None:
        """One row per gold task, same rows as the sheet."""
        register = self._gold_register(batch_id)
        if register is None:
            return None
        _, gold = register
        median_text = median_gold_answered_per_active_task_text(gold)
        all_median_text = _median_answered_per_gold_task_text(gold)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "task",
                "text",
                "expected",
                "status",
                "assigned",
                "answered",
                "correct",
                "median_gold_answered_per_active_task",
                "median_answered_per_gold_task",
                "median_correct_per_gold_task",
                "median_assigned_per_gold_task",
            ]
        )
        for g in gold:
            writer.writerow(
                [
                    _csv_cell(g["external_id"]),
                    _csv_cell(g["text"] or ""),
                    _csv_cell(g["expected_label"]),
                    _csv_cell(g["status"]),
                    g["assigned"],
                    g["answered"],
                    g["correct"],
                    median_text,
                    all_median_text,
                    _median_correct_per_gold_task_text(gold),
                    _median_assigned_per_gold_task_text(gold),
                ]
            )
        return out.getvalue()
