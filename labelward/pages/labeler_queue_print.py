"""Printable labeler queue sheet (one labeler's queue screen).

Both read the same store.assignments_for_labeler rows as the
queue screen, in the same queue order (rework first, then
pending, then the rest), so the paper queue cannot disagree
with the screen; the printable labeler report carries standing
and status counts, not this task-by-task queue. Blind like the
screen: only this labeler's own assignments, never another
labeler's name or answer.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_assign import LabelerQueueRow
from ..store_batches_labelers import LabelerRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_open_assignments_per_batch(
    queue: Sequence[LabelerQueueRow],
) -> Fraction | None:
    """Median open assignments per batch in one labeler's queue:
    each batch in the queue carries its open count (pending plus
    rework assignments for this labeler), weighted equally; the
    middle count, or the mean of the two middle counts for an
    even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Grouping is by batch
    id, so two batches sharing a name stay separate. A batch in
    the queue with nothing open counts its recorded zero; a
    batch with no assignment for this labeler is not in the
    queue and is not invented. With no assignment at all the
    median is undefined, never 0. No typical open count is
    imposed."""
    open_per_batch: dict[int, int] = {}
    for assignment in queue:
        batch_id = assignment["batch_id"]
        open_per_batch.setdefault(batch_id, 0)
        if assignment["status"] in ("pending", "rework"):
            open_per_batch[batch_id] += 1
    counts = sorted(open_per_batch.values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_open_assignments_per_batch_text(
    queue: Sequence[LabelerQueueRow],
) -> str:
    median = median_open_assignments_per_batch(queue)
    return "undefined" if median is None else f"{float(median):.2f}"


class LabelerQueuePrintStore(Protocol):
    def get_labeler(self, labeler_id: int) -> LabelerRow | None: ...

    def assignments_for_labeler(self, labeler_id: int) -> list[LabelerQueueRow]: ...


class LabelerQueuePrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelerQueuePrintStore: ...

    def labeler_queue_print_page(self, labeler_id: int) -> bytes | None:
        """One labeler's queue as a clean printed sheet: every
        assignment as the queue screen lists it, no form."""
        labeler = self.store.get_labeler(labeler_id)
        if not labeler:
            return None
        queue = self.store.assignments_for_labeler(labeler_id)
        counts = {
            status: sum(1 for a in queue if a["status"] == status)
            for status in ("pending", "rework", "submitted", "cancelled")
        }
        open_count = counts["pending"] + counts["rework"]
        median_text = median_open_assignments_per_batch_text(queue)
        body_rows = (
            "".join(
                f"<tr><td>#{a['id']}</td>"
                f'<td dir="auto">{esc(a["batch_name"])}</td>'
                f'<td dir="auto">{esc(a["external_id"])}</td>'
                f'<td dir="auto">{esc((a["text"] or a["image"] or "")[:80])}</td>'
                f"<td>{esc(a['kind'])}</td>"
                f"<td>{esc(a['status'])}</td></tr>"
                for a in queue
            )
            or '<tr><td colspan="6">Nothing assigned yet.</td></tr>'
        )
        body = (
            print_head(f"Printable labeler queue: {esc(labeler['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/labeler/{labeler_id}">Back to queue</a>
<a href="/labeler/{labeler_id}/queue.csv">Download queue as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeler queue: {esc(labeler["name"])}</h1>
<p>Assignments {len(queue)}. Submitted {counts["submitted"]}.
Pending {counts["pending"]}. Rework {counts["rework"]}.
Cancelled {counts["cancelled"]}. Open {open_count}
(pending + rework). Median open assignments per batch: {median_text}
(the middle open count per batch in this queue, each such batch
weighted equally; a batch in the queue with nothing open counts
its recorded zero, and with no assignment at all it is undefined;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical open count imposed).
The same queue as the labeler screen, in
queue order (rework first, then pending, then the rest), read
now; only this labeler's own work, never another labeler's
answer. Printing it records and clears nothing.</p>
<table><tr><th>Assignment</th><th>Batch</th><th>Task</th>
<th>Content</th><th>Kind</th><th>Status</th></tr>
{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def labeler_queue_csv(self, labeler_id: int) -> str | None:
        """One row per assignment, same rows and order as the sheet."""
        labeler = self.store.get_labeler(labeler_id)
        if not labeler:
            return None
        queue = self.store.assignments_for_labeler(labeler_id)
        median = median_open_assignments_per_batch(queue)
        median_text = "" if median is None else f"{float(median):.2f}"
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "assignment",
                "batch",
                "task",
                "content",
                "kind",
                "status",
                "median_open_assignments_per_batch",
            ]
        )
        for a in queue:
            writer.writerow(
                [
                    a["id"],
                    _csv_cell(a["batch_name"]),
                    _csv_cell(a["external_id"]),
                    _csv_cell((a["text"] or a["image"] or "")[:80]),
                    _csv_cell(a["kind"]),
                    _csv_cell(a["status"]),
                    median_text,
                ]
            )
        return out.getvalue()
