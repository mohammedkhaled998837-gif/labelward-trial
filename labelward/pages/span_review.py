"""Span review queue screen: differing span sets, assigned and tracked."""

from typing import TYPE_CHECKING, Protocol

from ..queue_counts import median_finish_phrase
from ..span_review import (
    SpanReviewCandidate,
    SpanReviewRow,
    SpanReviewSummary,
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


class SpanReviewStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def span_review(self, batch_id: int) -> SpanReviewSummary: ...


def _fields(
    candidates: list[SpanReviewCandidate], row: SpanReviewRow | None = None
) -> str:
    options = '<option value="">choose a differing span task</option>'
    for candidate in candidates:
        options += (
            f'<option value="{candidate["item_id"]}">'
            f"{esc(candidate['external_id'])} — "
            f"({esc(candidate['answers'])})</option>"
        )
    return assignment_queue_fields(
        options, "Reviewer", "reviewer", "What to check", row
    )


class SpanReviewPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> SpanReviewStore: ...

    def span_review_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.span_review(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        open_by = (
            ", ".join(
                f"{name} {count}"
                for name, count in sorted(report["open_by_reviewer"].items())
            )
            or "none"
        )
        open_items = ", ".join(report["open_items"]) or "none"
        median_phrase = median_finish_phrase(report["median_days_to_finish"])
        candidates = (
            "; ".join(
                f"{c['external_id']} ({c['answers']})" for c in report["candidates"]
            )
            or "none"
        )
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/span-review/{row['id']}"
            actions, standing = register_row_actions(
                self.form, base, row["withdrawn"], _fields(report["candidates"], row)
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['answers'])}</td>"
                f"<td>{esc(row['reviewer'])}</td>"
                + assignment_queue_cells(row, standing, actions)
            )
        if not rows:
            rows = (
                '<tr><td colspan="11">No span review assigned yet. '
                "Assign a differing span task below.</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Only tasks whose span sets differ can enter this queue:
        at least two labelers marked spans and their (label, start,
        end) sets are not identical. Identical sets and tasks with
        fewer than two span answers are never listed. Differing
        now: {esc(candidates)}. Assign one to a named reviewer
        with the assigned date and what to check — nothing is
        preselected and no deadline is invented.
        Standing {report["standing"]}, open {report["open"]},
        done {report["done"]}, withdrawn {report["withdrawn"]}
        named beside the total; done share {percent_text},
        {median_phrase} (done date minus assigned
        date over the standing done entries, the middle value;
        undefined when nothing is done, never 0, and no
        finish-time target is invented).
        Open by reviewer: {esc(open_by)}. Open now:
        {esc(open_items)}.</p>
        <p><a href="/batch/{batch_id}/span-review.csv">Download
        this queue as CSV</a> ·
        <a href="/batch/{batch_id}/span-review/print">Printable
        span review sheet</a>, the
        <a href="/span-review/decisions/print">Printable span
        review decisions</a> register, or its
        <a href="/span-review/decisions.csv">decisions CSV</a>.</p>
        <table><tr><th>Task</th><th>Span answers</th><th>Reviewer</th>
        <th>Assigned</th><th>What to check</th><th>State</th>
        <th>Done date</th><th>Done by</th><th>Done note</th>
        <th>Standing</th><th>Correct / withdraw / restore</th></tr>
        {rows}</table>
        <h2>Assign span review</h2>
        {
            self.form(
                f"/batch/{batch_id}/span-review",
                _fields(report["candidates"])
                + '<label>Recorded by <input name="actor" required></label>',
                "Assign span review",
            )
        }
        """
        return self.page(f"Span review queue — {batch['name']}", body, message, error)

    def span_review_print_page(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.span_review(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        open_by = (
            ", ".join(
                f"{name} {count}"
                for name, count in sorted(report["open_by_reviewer"].items())
            )
            or "none"
        )
        open_items = ", ".join(report["open_items"]) or "none"
        candidates = (
            "; ".join(
                f"{c['external_id']} ({c['answers']})" for c in report["candidates"]
            )
            or "none"
        )
        rows = ""
        for row in report["rows"]:
            standing = "withdrawn" if row["withdrawn"] else "standing"
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['answers'])}</td>"
                f"<td>{esc(row['reviewer'])}</td>"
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
                '<tr><td colspan="10">No span review assigned yet. '
                "Assign a differing span task on the queue screen.</td></tr>"
            )
        body = (
            print_head(
                f"Span review sheet: {esc(batch['name'])}",
                "56rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/span-review">Back to
span review queue</a> <a href="/batch/{batch_id}/span-review.csv">Span
review queue (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Span review sheet: {esc(batch["name"])}</h1>
<p>Only tasks whose span sets differ can enter this queue: at least
two labelers marked spans and their (label, start, end) sets are not
identical. Differing now: {esc(candidates)}. Nothing is preselected
and no deadline is invented; withdrawn entries stay named below and
stay out of every count. The median days to finish is done date
minus assigned date over the standing done entries, the middle
value; undefined when nothing is done, never 0, and no finish-time
target is invented.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Standing entries</td><td>{report["standing"]}</td></tr>
<tr><td>Open</td><td>{report["open"]}</td></tr>
<tr><td>Done</td><td>{report["done"]}</td></tr>
<tr><td>Withdrawn</td><td>{report["withdrawn"]}</td></tr>
<tr><td>Done share</td><td>{percent_text}</td></tr>
<tr><td>Median days to finish</td><td>{
                "undefined"
                if report["median_days_to_finish"] is None
                else format(report["median_days_to_finish"], "f")
            }</td></tr>
<tr><td>Open by reviewer</td><td>{esc(open_by)}</td></tr>
<tr><td>Open now</td><td>{esc(open_items)}</td></tr>
</table>
<h2>Span review entries</h2>
<table><tr><th>Task</th><th>Span answers</th><th>Reviewer</th>
<th>Assigned</th><th>What to check</th><th>State</th><th>Done date</th>
<th>Done by</th><th>Done note</th><th>Standing</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
