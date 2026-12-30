"""Archive screen: close a finished batch read-only, or restore it."""

from typing import TYPE_CHECKING, Protocol

from ..store_batch_archive import (
    BatchArchiveDecisionRow4044,
    BatchArchiveState,
)
from ..store_batches_types import BatchRow
from .all_batch_archive_decisions_print import (
    median_decisions_per_batch_text,
)
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class BatchArchiveStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def batch_archive_state(self, batch_id: int) -> BatchArchiveState: ...

    def list_batch_archive_decision_events4044(
        self,
    ) -> list[BatchArchiveDecisionRow4044]: ...


class BatchArchivePagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchArchiveStore: ...

    @staticmethod
    def _finished_share_text(state: BatchArchiveState) -> str:
        percent = state["finished_percent"]
        return "undefined" if percent is None else f"{percent:.2f}%"

    def batch_archive_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        state = self.store.batch_archive_state(batch_id)
        if state["archived"]:
            status = (
                f"<p><strong>Archived</strong> at "
                f"{esc(state['archived_at'] or '')} by "
                f"{esc(state['archived_by'] or '')}: "
                f"{esc(state['archive_reason'] or '')}. This batch is "
                "read-only: its screens and exports stay readable, "
                "but assigning, labeling, adjudicating, excluding, "
                "and renaming are refused until it is restored.</p>"
            )
            action = self.form(
                f"/batch/{batch_id}/archive/restore",
                '<label>Who restores it <input name="actor"></label> '
                '<label>Why <input name="reason"></label>',
                "Restore batch",
            )
        else:
            status = (
                "<p>Not archived. A batch can be archived only when "
                "every task is finished (final or excluded); then it "
                "becomes read-only so a closed batch cannot quietly "
                "change after delivery. Restoring it later needs a "
                "name and a reason, recorded the same way.</p>"
            )
            action = self.form(
                f"/batch/{batch_id}/archive",
                '<label>Who archives it <input name="actor"></label> '
                '<label>Why <input name="reason"></label>',
                "Archive finished batch",
            )
        median_text = median_decisions_per_batch_text(
            self.store.list_batch_archive_decision_events4044()
        )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        {status}
        <p>Median decisions per batch: {median_text} (the middle
        recorded archive/restore decision count per batch named
        in the all-batch register below, each such batch weighted
        equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical
        decision count imposed).</p>
        <table><tr><th>Tasks</th><th>Final</th><th>Excluded</th>
        <th>Unfinished</th></tr>
        <tr><td>{state["tasks"]}</td><td>{state["final"]}</td>
        <td>{state["excluded"]}</td><td>{state["unfinished"]}</td>
        </tr></table>
        <p>Finished share {self._finished_share_text(state)}:
        final plus excluded over all tasks, beside the counts
        above. With no tasks it is undefined, never 0, and no
        finished-share target is set for you; archiving still
        needs every task finished.</p>
        {action}
        <p><a href="/batch/{batch_id}/archive.csv">Download this
        archive state as CSV</a>, or open the
        <a href="/batch/{batch_id}/archive/print">Printable batch
        archive</a> sheet, the
        <a href="/batch/{batch_id}/archive-history/print">
        Printable archive decisions</a> register, or its
        <a href="/batch/{batch_id}/archive-history.csv">Archive
        decisions as CSV</a>, the
        <a href="/batch-archive-decisions/print">Printable
        batch-archive decisions across batches</a> register, or its
        <a href="/batch-archive-decisions.csv">Batch-archive
        decisions across batches as CSV</a>.</p>
        """
        return self.page(f"Batch archive — {batch['name']}", body, message, error)

    def batch_archive_print_page(self, batch_id: int) -> bytes | None:
        """The archive state as a clean printed sheet: same state
        as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        state = self.store.batch_archive_state(batch_id)
        if state["archived"]:
            status = (
                f"<p><strong>Archived</strong> at "
                f"{esc(state['archived_at'] or '')} by "
                f"{esc(state['archived_by'] or '')}: "
                f"{esc(state['archive_reason'] or '')}. This batch is "
                "read-only: its screens and exports stay readable, "
                "but work on it is refused naming the archive until "
                "it is restored with a name and a reason.</p>"
            )
        else:
            status = (
                "<p><strong>Not archived.</strong> A batch can be "
                "archived only when every task is finished (final or "
                "excluded, none unfinished), with who archives it "
                "and why; no retention period is invented.</p>"
            )
        body = (
            print_head(f"Batch archive — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/archive">
Back to batch archive</a>
<a href="/batch/{batch_id}/archive.csv">
Download this archive state as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch archive — {esc(batch["name"])}</h1>
{status}
<table><tr><th>Tasks</th><th>Final</th><th>Excluded</th>
<th>Unfinished</th></tr>
<tr><td>{state["tasks"]}</td><td>{state["final"]}</td>
<td>{state["excluded"]}</td><td>{state["unfinished"]}</td>
</tr></table>
<p>Finished share {self._finished_share_text(state)}: final
plus excluded over all tasks, beside the counts above. With
no tasks it is undefined, never 0, and no finished-share
target is set for you; archiving still needs every task
finished.</p>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
