"""Batch overview/quality screen methods; behavior unchanged."""

from typing import TYPE_CHECKING

from ..batch_summary_print import batch_summary, batch_summary_csv
from ..items_sheet import (
    median_answers_per_task_text,
    task_page_rows,
    tasks_csv,
)
from .batches_overview_page import BatchesOverviewPageMixin
from .batches_overview_types import BatchEvent as BatchEvent
from .batches_overview_types import InstructionSet as InstructionSet
from .batches_overview_types import LabelerEntry as LabelerEntry
from .batches_overview_types import OverviewBatch as OverviewBatch
from .batches_overview_types import OverviewQuality as OverviewQuality
from .batches_overview_types import OverviewStore as OverviewStore
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_banner

# The real store rows these screens read, named as the screens name them.


class BatchesOverviewPagesMixin(BatchesOverviewPageMixin, PagesShellContract):
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> OverviewStore: ...

    def batch_summary_print_page(self, batch_id: int) -> bytes | None:
        """The batch summary as a clean printed page: identity,
        progress, finals per label and per-labeler counts, reading
        the same batch row and quality report the batch screen
        shows. No editing controls or navigation; an archived
        batch prints named archived."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        summary = batch_summary(batch, self.store.quality(batch_id))

        def measure_rows(rows: list[tuple[str, str]]) -> str:
            return "".join(
                f"<tr><td>{esc(label)}</td><td>{esc(value)}</td></tr>"
                for label, value in rows
            )

        label_rows = (
            "".join(
                f"<tr><td>{esc(label)}</td><td>{count}</td></tr>"
                for label, count in summary["label_rows"]
            )
            or '<tr><td colspan="2">This batch has no labels.</td></tr>'
        )
        labeler_rows = (
            "".join(
                f"<tr><td>{esc(row['name'])}</td><td>{row['assigned']}</td>"
                f"<td>{row['submitted']}</td><td>{row['pending']}</td>"
                f"<td>{row['rework']}</td><td>{row['cancelled']}</td></tr>"
                for row in summary["labeler_rows"]
            )
            or '<tr><td colspan="6">No assignments yet.</td></tr>'
        )
        body = (
            print_head(f"Batch summary: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/summary-print.csv">Batch summary (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Batch summary: {esc(batch["name"])}</h1>
<p>Identity, progress, finals per label and per-labeler counts for
this batch, from the same records the batch screen shows. A share
with nothing behind it is undefined, never 0, and the program sets
no threshold for what these numbers should be.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
{measure_rows(summary["identity"])}</table>
<h2>Progress</h2>
<table><tr><th>Measure</th><th>Value</th></tr>
{measure_rows(summary["progress"])}</table>
<h2>Final labels per label</h2>
<p>Median finals per label is the middle per-label final count
over every label in the label set (the mean of the two middle
counts for an even number of labels; median definition:
NIST/SEMATECH e-Handbook 1.3.5.1); a label with no finals counts
a real 0, with no labels it is undefined, never 0, and no typical
finals-per-label count is set.</p>
<table><tr><th>Label</th><th>Finals</th></tr>{label_rows}</table>
<h2>Assignment per labeler</h2>
<table><tr><th>Labeler</th><th>Assigned</th><th>Submitted</th>
<th>Pending</th><th>Rework</th><th>Cancelled</th></tr>
{labeler_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def batch_summary_csv(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        return batch_summary_csv(batch, self.store.quality(batch_id))

    def items_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        rows = ""
        for state, row in zip(
            quality["states"], task_page_rows(quality["states"]), strict=True
        ):
            rows += (
                f'<tr><td><a href="/item/{state["item"]["id"]}">'
                f"{esc(row['task'])}</a></td>"
                f'<td dir="auto">{esc(row["content"])}</td>'
                f"<td>{esc(row['answers'])}</td>"
                f"<td>{esc(row['final'] or '—')}</td>"
                f"<td>{esc(row['provenance_or_why_no_final'])}</td></tr>"
            )
        median_text = median_answers_per_task_text(quality["states"])
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Tasks {quality["items_total"]} · Final {quality["final_total"]}
        · No final {quality["items_total"] - quality["final_total"]}
        · Median answers per task: {median_text} (the middle
        active-answer count over every listed task, the mean of
        the two middle counts for an even task count, after the
        NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
        Measures of Location; withdrawn answers stay out, a task
        with no active answer counts 0, no listed task leaves it
        undefined, and no typical answers-per-task is set).</p>
        <table><tr><th>Task</th><th>Content</th><th>Answers</th>
        <th>Final</th><th>Provenance / why no final</th></tr>{rows}</table>
        <p><a href="/batch/{batch_id}/items.csv">Download these
        tasks as CSV</a>, or open the
        <a href="/batch/{batch_id}/items/print">Printable tasks</a>
        sheet.</p>
        """
        return self.page(f"Tasks — {batch['name']}", body, message, error)

    def items_print_page(self, batch_id: int) -> bytes | None:
        """The tasks list as a clean printed sheet: same rows as
        the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        sheet_rows = task_page_rows(quality["states"])
        rows = "".join(
            f"<tr><td>{esc(row['task'])}</td>"
            f'<td dir="auto">{esc(row["content"])}</td>'
            f"<td>{esc(row['answers'])}</td>"
            f"<td>{esc(row['final'] or '—')}</td>"
            f"<td>{esc(row['provenance_or_why_no_final'])}</td></tr>"
            for row in sheet_rows
        )
        archived = archived_banner(
            batch["archived_at"], batch["archived_by"], "its tasks print as recorded"
        )
        empty = "<p>No tasks in this batch yet.</p>" if not sheet_rows else ""
        body = (
            print_head(f"Tasks — {esc(batch['name'])}", "64rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/items">
Back to tasks</a>
<a href="/batch/{batch_id}/items.csv">
Download these tasks as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable tasks — {esc(batch["name"])}</h1>
{archived}
<p>Tasks {quality["items_total"]} · Final {quality["final_total"]}
· No final {quality["items_total"] - quality["final_total"]}
· Median answers per task: {median_answers_per_task_text(quality["states"])} (the middle
active-answer count over every listed task, the mean of the two
middle counts for an even task count, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location;
withdrawn answers stay out, a task with no active answer counts
0, no listed task leaves it undefined, and no typical
answers-per-task is set)</p>
{empty}
<table><tr><th>Task</th><th>Content</th><th>Answers</th>
<th>Final</th><th>Provenance / why no final</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def items_csv(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        return tasks_csv(self.store.quality(batch_id)["states"])
