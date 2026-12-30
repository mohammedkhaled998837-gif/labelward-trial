"""Rework queue screen: adjudicated disagreements, assigned and tracked."""

from typing import TYPE_CHECKING, Protocol

from ..queue_counts import median_finish_phrase
from ..rework_queue import (
    ReworkCandidate,
    ReworkReport,
    ReworkRow,
)
from ..store_batches_types import BatchRow
from .common import (
    PagesShellContract,
    esc,
)
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    assignment_queue_cells,
    assignment_queue_fields,
    register_row_actions,
)


class ReworkStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def rework_queue(self, batch_id: int) -> ReworkReport: ...


def _fields(candidates: list[ReworkCandidate], row: ReworkRow | None = None) -> str:
    options = '<option value="">choose an adjudicated disagreement</option>'
    for candidate in candidates:
        options += (
            f'<option value="{candidate["item_id"]}">'
            f"{esc(candidate['external_id'])} — final "
            f"{esc(candidate['final_label'])} "
            f"({esc(candidate['answers'])})</option>"
        )
    return assignment_queue_fields(options, "Assignee", "assignee", "What to redo", row)


class ReworkQueuePagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> ReworkStore: ...

    def rework_queue_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.rework_queue(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        open_by = (
            ", ".join(
                f"{name} {count}"
                for name, count in sorted(report["open_by_assignee"].items())
            )
            or "none"
        )
        open_items = ", ".join(report["open_items"]) or "none"
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/rework-queue/{row['id']}"
            actions, standing = register_row_actions(
                self.form, base, row["withdrawn"], _fields(report["candidates"], row)
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['final_label'])}</td>"
                f"<td>{esc(row['assignee'])}</td>"
                + assignment_queue_cells(row, standing, actions)
            )
        if not rows:
            rows = (
                '<tr><td colspan="11">No rework assigned yet. Assign '
                "an adjudicated disagreement below.</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Only adjudicated disagreements can enter this queue: a task
        whose answers disagreed and whose final label was adjudicated.
        Agreed or unadjudicated tasks are never listed. Assign one to
        a named person with the assigned date and what to redo —
        nothing is preselected and no deadline is invented.
        Standing {report["standing"]}, open {report["open"]},
        done {report["done"]}, withdrawn {report["withdrawn"]}
        named beside the total; done share {percent_text},
        {median_finish_phrase(report["median_days_to_finish"])} for the standing done
        entries (done date minus assigned date; undefined, never
        0, when nothing is done, and no finish-time target is
        invented). Open by assignee: {esc(open_by)}. Open now:
        {esc(open_items)}.</p>
        <p><a href="/batch/{batch_id}/rework-queue.csv">Download
        this queue as CSV</a> ·
        <a href="/batch/{batch_id}/rework-queue/print">Printable
        rework queue sheet</a> ·
        <a href="/rework-queue/decisions/print">Printable rework
        queue decisions</a> ·
        <a href="/rework-queue/decisions.csv">Rework queue
        decisions CSV</a>.</p>
        <table><tr><th>Task</th><th>Final</th><th>Assignee</th>
        <th>Assigned</th><th>What to redo</th><th>State</th>
        <th>Done date</th><th>Done by</th><th>Done note</th>
        <th>Standing</th><th>Correct / withdraw / restore</th></tr>
        {rows}</table>
        <h2>Assign rework</h2>
        {
            self.form(
                f"/batch/{batch_id}/rework-queue",
                _fields(report["candidates"])
                + '<label>Recorded by <input name="actor" required></label>',
                "Assign rework",
            )
        }
        """
        return self.page(f"Rework queue — {batch['name']}", body, message, error)

    def rework_queue_print_page(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.rework_queue(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        open_by = (
            ", ".join(
                f"{name} {count}"
                for name, count in sorted(report["open_by_assignee"].items())
            )
            or "none"
        )
        open_items = ", ".join(report["open_items"]) or "none"
        rows = ""
        for row in report["rows"]:
            standing = "withdrawn" if row["withdrawn"] else "standing"
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['final_label'])}</td>"
                f"<td>{esc(row['assignee'])}</td>"
                f"<td>{esc(row['assigned_date'])}</td>"
                f"<td>{esc(row['note'])}</td>"
                f"<td>{esc(row['state'])}</td>"
                f"<td>{esc(row['done_date'] or '')}</td>"
                f"<td>{esc(row['done_by'] or '')}</td>"
                f"<td>{esc(row['done_note'] or '')}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="10">No rework assigned yet. Assign '
                "an adjudicated disagreement on the rework queue "
                "screen.</td></tr>"
            )
        body = (
            print_head(
                f"Rework queue sheet: {esc(batch['name'])}",
                "56rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/rework-queue">Back to
rework queue</a> <a href="/batch/{batch_id}/rework-queue.csv">Rework
queue (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Rework queue sheet: {esc(batch["name"])}</h1>
<p>Only adjudicated disagreements enter this queue; agreed or
unadjudicated tasks are never listed. Nothing is preselected and
no deadline is invented. Withdrawn entries stay named below and
stay out of every count; the done share is undefined, never 0,
when nothing stands, and the median days to finish (done date
minus assigned date over the standing done entries) is undefined,
never 0, when nothing is done; no finish-time target is
invented.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Standing</td><td>{report["standing"]}</td></tr>
<tr><td>Open</td><td>{report["open"]}</td></tr>
<tr><td>Done</td><td>{report["done"]}</td></tr>
<tr><td>Withdrawn</td><td>{report["withdrawn"]}</td></tr>
<tr><td>Done share</td><td>{percent_text}</td></tr>
<tr><td>Median days to finish</td><td>{
                "undefined"
                if report["median_days_to_finish"] is None
                else format(report["median_days_to_finish"], "f")
            }</td></tr>
<tr><td>Open by assignee</td><td>{esc(open_by)}</td></tr>
<tr><td>Open now</td><td>{esc(open_items)}</td></tr>
</table>
<h2>Rework entries</h2>
<table><tr><th>Task</th><th>Final</th><th>Assignee</th>
<th>Assigned</th><th>What to redo</th><th>State</th>
<th>Done date</th><th>Done by</th><th>Done note</th>
<th>Standing</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
