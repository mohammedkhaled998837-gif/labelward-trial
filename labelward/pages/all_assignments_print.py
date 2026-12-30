"""Printable assignments register across batches and CSV.

Both read the same assignments rows each batch screen counts,
batch by batch in task order (primary before overlap on the same
task), so the paper register cannot disagree with the screen. The
per-batch assignments sheet covers one batch each, a labeler
queue is one labeler's own, and the workload sheets print counts
only; this register names who has which task across every batch,
with kind, status, and cited instruction version — never an
answer or a final.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_assign import AllAssignmentRow4054
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import assignment_csv_row


class AllAssignmentsPrintStore4054(Protocol):
    def list_all_assignments4054(self) -> list[AllAssignmentRow4054]: ...


def _version_text4054(row: AllAssignmentRow4054) -> str:
    version = row["instruction_version_id"]
    return f"version {version}" if version is not None else "none cited"


def median_all_assignments_per_labeler(
    rows: Sequence[AllAssignmentRow4054],
) -> Fraction | None:
    """Median assignment count per labeler named in the register
    across batches: each such labeler weighted equally; the
    middle count, or the mean of the two middle counts for an
    even labeler count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A labeler holding no
    assignment in the register is not invented as a zero; with
    no assignment at all the median is undefined, never 0. No
    typical assignment count is invented."""
    counts = sorted(Counter(r["labeler_id"] for r in rows).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_assignments_per_labeler_text(
    rows: Sequence[AllAssignmentRow4054],
) -> str:
    median = median_all_assignments_per_labeler(rows)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_assignments_per_batch(
    rows: Sequence[AllAssignmentRow4054],
) -> Fraction | None:
    """Median assignment count per batch named in the register
    across batches: each such batch weighted equally; the
    middle count, or the mean of the two middle counts for an
    even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch holding no
    assignment in the register is not invented as a zero; with
    no assignment at all the median is undefined, never 0. No
    typical assignment count is invented."""
    counts = sorted(Counter(r["batch_id"] for r in rows).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_assignments_per_batch_text(
    rows: Sequence[AllAssignmentRow4054],
) -> str:
    median = median_all_assignments_per_batch(rows)
    return "undefined" if median is None else f"{float(median):.2f}"


class AllAssignmentsPrintPagesMixin4054:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllAssignmentsPrintStore4054: ...

    def all_assignments_print_page4054(self) -> bytes:
        """Every assignment across batches on one clean sheet:
        batch, task, labeler, kind, status, cited instruction
        version, and when created, batch by batch in task order;
        no form, no answer. Printing it assigns and undoes
        nothing."""
        rows = self.store.list_all_assignments4054()
        kinds = Counter(r["kind"] for r in rows)
        statuses = Counter(r["status"] for r in rows)
        batches = {r["batch_id"] for r in rows}
        labelers = {r["labeler_id"] for r in rows}
        tasks = {(r["batch_id"], r["item_id"]) for r in rows}
        kind_text = ", ".join(f"{k} {kinds[k]}" for k in sorted(kinds)) or "none"
        status_text = (
            ", ".join(f"{k} {statuses[k]}" for k in sorted(statuses)) or "none"
        )
        body_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(r["batch_name"])}</td>'
                f'<td dir="auto">{esc(r["external_id"])}</td>'
                f'<td dir="auto">{esc(r["labeler_name"])}</td>'
                f"<td>{esc(r['kind'])}</td><td>{esc(r['status'])}</td>"
                f"<td>{esc(_version_text4054(r))}</td>"
                f"<td>{esc(r['created_at'])}</td></tr>"
                for r in rows
            )
            or '<tr><td colspan="7">No assignments yet in any batch.</td></tr>'
        )
        body = (
            print_head("Printable assignments across batches", "60rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/all-assignments.csv">Download assignments across batches
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable assignments across batches</h1>
<p>Assignments {len(rows)}. Batches {len(batches)}.
Labelers {len(labelers)}. Tasks {len(tasks)}. By kind:
{esc(kind_text)}. By status: {esc(status_text)}.
Median assignments per labeler: {median_all_assignments_per_labeler_text(rows)}
(the middle
assignment count per labeler named in this register across
batches, each such labeler weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical assignment count
imposed). Median assignments per batch: {median_all_assignments_per_batch_text(rows)}
(the middle
assignment count per batch named in this register, each such
batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, a
batch holding no assignment is not invented as a zero, and no
typical assignment count is imposed). The same
assignments as each batch screen, read now, batch by batch in task
order; printing it assigns and undoes nothing, and no answer or
final appears here.</p>
<table><tr><th>Batch</th><th>Task</th><th>Labeler</th><th>Kind</th>
<th>Status</th><th>Instruction version</th><th>Created</th></tr>
{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_assignments_csv4054(self) -> str:
        """One row per assignment across batches, same rows as
        the sheet."""
        rows = self.store.list_all_assignments4054()
        median_text = median_all_assignments_per_labeler_text(rows)
        batch_median_text = median_all_assignments_per_batch_text(rows)
        return csv_text(
            [
                "batch",
                "task",
                "labeler",
                "kind",
                "status",
                "instruction_version",
                "created",
                "median_all_assignments_per_labeler",
                "median_all_assignments_per_batch",
            ],
            (
                [
                    *assignment_csv_row(row, row["batch_name"]),
                    median_text,
                    batch_median_text,
                ]
                for row in rows
            ),
        )
