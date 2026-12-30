"""Printable batch assignment register sheet and CSV (batch screen).

Both read the same assignments_for_batch rows the batch screen's
Assignment section counts per labeler, task by task, so the paper
register cannot disagree with the screen. The batch summary prints
per-labeler counts only and a labeler queue is one labeler's own;
this register names who has which task, primary or overlap, and
its status — never an answer or a final.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_assign import BatchAssignmentRow
from ..store_batches_types import BatchRow
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_banner, assignment_csv_row


class BatchAssignmentsPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def assignments_for_batch(self, batch_id: int) -> list[BatchAssignmentRow]: ...


def _version_text(row: BatchAssignmentRow) -> str:
    version = row["instruction_version_id"]
    return f"version {version}" if version is not None else "none cited"


def _median_count(counts: list[int]) -> Fraction | None:
    ordered = sorted(counts)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Fraction(ordered[middle])
    return Fraction(ordered[middle - 1] + ordered[middle], 2)


def median_batch_assignments_per_labeler(
    rows: Sequence[BatchAssignmentRow],
) -> Fraction | None:
    """Median assignment count per labeler named in this batch:
    each such labeler weighted equally; the middle count, or the
    mean of the two middle counts for an even labeler count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A labeler holding no assignment in
    the batch is not invented as a zero; with no assignment at
    all the median is undefined, never 0. No typical assignment
    count is invented."""
    return _median_count(list(Counter(r["labeler_id"] for r in rows).values()))


def median_batch_assignments_per_labeler_text(
    rows: Sequence[BatchAssignmentRow],
) -> str:
    median = median_batch_assignments_per_labeler(rows)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_batch_assignments_per_task(
    rows: Sequence[BatchAssignmentRow],
) -> Fraction | None:
    """Median assignment count per task named in this batch:
    each such task weighted equally; the middle count, or the
    mean of the two middle counts for an even task count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A task holding no assignment in
    the batch is not invented as a zero; with no assignment at
    all the median is undefined, never 0. No typical assignment
    count is invented."""
    return _median_count(list(Counter(r["item_id"] for r in rows).values()))


def median_batch_assignments_per_task_text(
    rows: Sequence[BatchAssignmentRow],
) -> str:
    median = median_batch_assignments_per_task(rows)
    return "undefined" if median is None else f"{float(median):.2f}"


class BatchAssignmentsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchAssignmentsPrintStore: ...

    def batch_assignments_print_page(self, batch_id: int) -> bytes | None:
        """Every assignment of the batch as a clean printed sheet:
        task, labeler, kind, status, cited instruction version,
        and when created, in task order; no form, no answer."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        rows = self.store.assignments_for_batch(batch_id)
        kinds = Counter(r["kind"] for r in rows)
        statuses = Counter(r["status"] for r in rows)
        labelers = {r["labeler_id"] for r in rows}
        tasks = {r["item_id"] for r in rows}
        kind_text = ", ".join(f"{k} {kinds[k]}" for k in sorted(kinds)) or "none"
        status_text = (
            ", ".join(f"{k} {statuses[k]}" for k in sorted(statuses)) or "none"
        )
        body_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(r["external_id"])}</td>'
                f'<td dir="auto">{esc(r["labeler_name"])}</td>'
                f"<td>{esc(r['kind'])}</td><td>{esc(r['status'])}</td>"
                f"<td>{esc(_version_text(r))}</td>"
                f"<td>{esc(r['created_at'])}</td></tr>"
                for r in rows
            )
            or '<tr><td colspan="6">No assignments yet in this batch.</td></tr>'
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its assignments print as recorded",
        )
        body = (
            print_head(f"Printable batch assignments — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/assignments.csv">Download batch
assignments as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch assignments — {esc(batch["name"])}</h1>
{archived}<p>Assignments {len(rows)}. Labelers {len(labelers)}.
Tasks {len(tasks)}. By kind: {esc(kind_text)}. By status:
{esc(status_text)}.
Median assignments per labeler: {median_batch_assignments_per_labeler_text(rows)}
(the middle assignment count per labeler named in this batch,
each such labeler weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical assignment count imposed).
Median assignments per task: {median_batch_assignments_per_task_text(rows)}
(the middle assignment count per task named in this batch,
each such task weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical assignment count imposed). The same
assignments as the batch screen,
read now, task by task; printing it assigns and undoes nothing,
and no answer or final appears here.</p>
<table><tr><th>Task</th><th>Labeler</th><th>Kind</th><th>Status</th>
<th>Instruction version</th><th>Created</th></tr>{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def batch_assignments_csv(self, batch_id: int) -> str | None:
        """One row per assignment, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        rows = self.store.assignments_for_batch(batch_id)
        median_text = median_batch_assignments_per_labeler_text(rows)
        median_task_text = median_batch_assignments_per_task_text(rows)
        return csv_text(
            [
                "task",
                "labeler",
                "kind",
                "status",
                "instruction_version",
                "created",
                "median_batch_assignments_per_labeler",
                "median_batch_assignments_per_task",
            ],
            ([*assignment_csv_row(row), median_text, median_task_text] for row in rows),
        )
