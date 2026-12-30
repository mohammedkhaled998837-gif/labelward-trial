"""Screen page methods split from web.py; behavior unchanged."""

import io
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_decimal_counts
from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow, ImportReportRow
from ..store_common import _csv_cell
from ..store_delivery_checklist import OverdueChecklistRow
from .common import CSS, esc
from .deleted_batches_print import median_deleted_batches_text
from .import_reports_print import ImportReportsPrintPagesMixin
from .print_style import PRINT_SIGN_FOOTER, print_head


class DashboardStore(Protocol):
    """The store surface the dashboard page uses."""

    path: str

    def list_batches(self) -> list[BatchRow]: ...

    def list_import_reports(self, limit: int) -> list[ImportReportRow]: ...

    def count_import_reports(self) -> int: ...

    def list_deleted_batches(self) -> list[EventRow]: ...

    def overdue_checklist_items(self) -> list[OverdueChecklistRow]: ...


class DashboardPagesMixin(ImportReportsPrintPagesMixin):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    host: str
    port: int
    csrf_token: str

    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> DashboardStore: ...
    # ------------------------------------------------------------- helpers

    def page(
        self,
        title: str,
        body: str,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        banner = ""
        if message:
            banner += f'<p class="ok">{esc(message)}</p>'
        if error:
            banner += f'<p class="error">{esc(error)}</p>'
        return (
            '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f"<title>{esc(title)} — Labelward</title><style>{CSS}</style>"
            '</head><body><nav><a href="/">Labelward</a>'
            '<a href="/import">Import a batch</a>'
            '<a href="/labelers">Labelers</a>'
            '<a href="/projects">Projects</a>'
            '<a href="/instructions">Instructions</a>'
            '<a href="/errors">Repeated errors</a>'
            '<a href="/training">Training</a>'
            '<a href="/month">Month</a>'
            '<a href="/periods">Periods</a>'
            '<a href="/wages">Hours and pay</a>'
            '<a href="/quiz">Guideline quiz</a>'
            '<a href="/workload">Workload</a>'
            '<a href="/labeler-load">Labeler load</a>'
            '<a href="/handover">Shift handover</a>'
            '<a href="/item-notes">Item questions</a>'
            '<a href="/backup">Backup</a></nav>'
            f"<h1>{esc(title)}</h1>{banner}{body}</body></html>"
        ).encode()

    def csrf_field(self) -> str:
        return f'<input type="hidden" name="csrf_token" value="{esc(self.csrf_token)}">'

    def form(self, action: str, inner: str, submit_label: str) -> str:
        return (
            f'<form method="post" action="{esc(action)}">'
            f"{self.csrf_field()}{inner}"
            f'<p><button type="submit">{esc(submit_label)}</button></p></form>'
        )

    # --------------------------------------------------------------- pages

    @staticmethod
    def _median_batch_tasks(batches: list[BatchRow]) -> Decimal | None:
        """Median task count of standing batches: the middle count,
        or the mean of the two middle counts for an even number of
        standing batches (NIST/SEMATECH e-Handbook 1.3.5.1).
        Archived batches stay out; with no standing batch the
        median is undefined, never 0."""
        return median_decimal_counts(
            b["item_count"] for b in batches if b["archived_at"] is None
        )

    @staticmethod
    def _median_batch_tasks_text(batches: list[BatchRow]) -> str:
        median = DashboardPagesMixin._median_batch_tasks(batches)
        return "undefined" if median is None else format(median, ".2f")

    @staticmethod
    def _median_batch_labels(batches: list[BatchRow]) -> Decimal | None:
        """Median label count per standing batch: the middle count,
        or the mean of the two middle counts for an even number of
        standing batches (NIST/SEMATECH e-Handbook 1.3.5.1).
        Archived batches stay out; with no standing batch the
        median is undefined, never 0."""
        return median_decimal_counts(
            len(b["label_set"]) for b in batches if not b["archived_at"]
        )

    @staticmethod
    def _median_batch_labels_text(batches: list[BatchRow]) -> str:
        median = DashboardPagesMixin._median_batch_labels(batches)
        return "undefined" if median is None else format(median, ".2f")

    @staticmethod
    def _median_batch_overlap(batches: list[BatchRow]) -> Decimal | None:
        """Median entered overlap per standing batch: the middle
        double-labeled task count the lead entered, or the mean of
        the two middle counts for an even number of such batches
        (NIST/SEMATECH e-Handbook 1.3.5.1). A standing batch with
        no overlap recorded yet stays out and invents no zero; an
        entered 0 counts as recorded. Archived batches stay out;
        with no standing batch carrying a recorded overlap the
        median is undefined, never 0, and no typical overlap count
        is imposed."""
        return median_decimal_counts(
            overlap
            for b in batches
            if b["archived_at"] is None and (overlap := b["overlap_count"]) is not None
        )

    @staticmethod
    def _median_batch_overlap_text(batches: list[BatchRow]) -> str:
        median = DashboardPagesMixin._median_batch_overlap(batches)
        return "undefined" if median is None else format(median, ".2f")

    def dashboard(self, message: str | None = None, error: str | None = None) -> bytes:
        batches = self.store.list_batches()
        median_text = self._median_batch_tasks_text(batches)
        median_overlap_text = self._median_batch_overlap_text(batches)
        median_deleted_text = median_deleted_batches_text(
            self.store.list_deleted_batches()
        )
        rows = (
            "".join(
                f'<tr><td><a href="/batch/{b["id"]}">{esc(b["name"])}</a></td>'
                f"<td>{esc(b['task_type'])}</td><td>{b['item_count']}</td>"
                f"<td>{esc(', '.join(b['label_set']))}</td>"
                f"<td>{esc(b['created_at'])}</td></tr>"
                for b in batches
            )
            or '<tr><td colspan="5">No batches yet. Import one to start.</td></tr>'
        )
        reports = self.store.list_import_reports(10)
        reports_total = self.store.count_import_reports()
        reports_heading = (
            f"Recent import reports (latest {len(reports)} of {reports_total})"
            if reports_total > len(reports)
            else "Recent import reports"
        )
        report_rows = (
            "".join(
                f'<tr><td><a href="/import-report/{r["id"]}">#{r["id"]}</a></td>'
                f"<td>{esc(r['batch_name'])}</td><td>{r['records_read']}</td>"
                f"<td>{r['records_imported']}</td><td>{r['records_rejected']}</td>"
                f"<td>{esc(r['created_at'])}</td></tr>"
                for r in reports
            )
            or '<tr><td colspan="6">No imports yet.</td></tr>'
        )
        overdue = self.store.overdue_checklist_items()
        overdue_rows = "".join(
            f'<tr><td><a href="/batch/{o["batch_id"]}/delivery-checklist">'
            f"{esc(o['item'])}</a></td><td>{esc(o['batch_name'])}</td>"
            f"<td>{esc(o['owner'])}</td><td>{esc(o['due_date'])}</td>"
            "<td>overdue, still missing</td></tr>"
            for o in overdue
        )
        overdue_block = (
            "<h2>Overdue, still missing</h2>"
            "<p>Delivery checklist items past their due date with no "
            "outcome recorded yet. They stay here until done or "
            "withdrawn is recorded.</p>"
            "<table><tr><th>Item</th><th>Batch</th><th>Owner</th>"
            f"<th>Due</th><th>Standing</th></tr>{overdue_rows}</table>"
            if overdue
            else ""
        )
        body = f"""
        {overdue_block}
        <p class="muted">Local screen on {esc(self.host)}:{self.port};
        database <code>{esc(self.store.path)}</code>.</p>
        <h2>Batches</h2>
        <p>Median standing batch tasks: {median_text} (the middle
        task count of the standing batches, or the mean of the two
        middle counts; archived batches stay out, and with no
        standing batch it is undefined, never 0; median definition:
        NIST/SEMATECH e-Handbook 1.3.5.1). No typical batch size is
        set.</p>
        <p>Median labels per standing batch: {self._median_batch_labels_text(batches)}
        (the middle label count of the standing batches, or the mean
        of the two middle counts; archived batches stay out, and
        with no standing batch it is undefined, never 0; median
        definition: NIST/SEMATECH e-Handbook 1.3.5.1). No label-set size is set.</p>
        <p>Median entered overlap per standing batch: {median_overlap_text}
        (the middle double-labeled task count the lead entered for
        a standing batch, or the mean of the two middle counts; a
        standing batch with no overlap recorded yet stays out and
        invents no zero, an entered 0 counts as recorded, archived
        batches stay out, and with no standing batch carrying a
        recorded overlap it is undefined, never 0; median
        definition: NIST/SEMATECH e-Handbook 1.3.5.1). No typical
        overlap count is set.</p>
        <p><a href="/batches.csv">Batches CSV</a>, or open the
        <a href="/batches/print">Printable batches sheet</a>.</p>
        <p><a href="/batches/deleted/print">Printable deleted
        batches</a> register ·
        <a href="/batches/deleted.csv">Deleted batches (CSV)</a>.
        Median deleted batches per recorded detail: {median_deleted_text}
        (the middle deletion count per distinct recorded detail in
        the register, or the mean of the two middle counts; each
        recorded detail weighted equally; a standing batch stays
        outside and invents no zero, a deletion with no recorded
        detail is excluded, and with no recorded detail it is
        undefined, never 0; median definition: NIST/SEMATECH
        e-Handbook 1.3.5.1). No typical deletion count is set.</p>
        <p><a href="/dashboard.csv">Dashboard CSV</a>, or open the
        <a href="/dashboard/print">Printable dashboard sheet</a>.</p>
        <table><tr><th>Name</th><th>Type</th><th>Tasks</th><th>Labels</th>
        <th>Created</th></tr>{rows}</table>
        <h2>{esc(reports_heading)}</h2>
        <p><a href="/import-reports.csv">Import reports CSV</a>, or open
        the <a href="/import-reports/print">Printable import reports
        sheet</a> with every report, not only the latest.</p>
        <table><tr><th>Report</th><th>Batch name</th><th>Read</th>
        <th>Imported</th><th>Rejected</th><th>When</th></tr>{report_rows}</table>
        """
        return self.page("Labelward", body, message, error)

    def batches_csv(self) -> bytes:
        """Every batch as CSV: same batches as the home screen and
        the printed sheet, one row per batch, archived named."""
        batches = self.store.list_batches()
        median = self._median_batch_tasks(batches)
        median_cell = "" if median is None else format(median, ".2f")
        median_labels = self._median_batch_labels(batches)
        median_labels_cell = (
            "" if median_labels is None else format(median_labels, ".2f")
        )
        median_overlap = self._median_batch_overlap(batches)
        median_overlap_cell = (
            "" if median_overlap is None else format(median_overlap, ".2f")
        )
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "id",
                "name",
                "type",
                "tasks",
                "state",
                "labels",
                "detail",
                "created",
                "median_tasks",
                "median_labels",
                "median_overlap_per_standing_batch",
            ]
        )
        for batch in batches:
            archived = batch["archived_at"] is not None
            detail = (
                f"archived by {batch['archived_by']}: {batch['archive_reason']}"
                if archived
                else ""
            )
            writer.writerow(
                [
                    batch["id"],
                    _csv_cell(batch["name"]),
                    _csv_cell(batch["task_type"]),
                    batch["item_count"],
                    "archived" if archived else "active",
                    _csv_cell(", ".join(batch["label_set"])),
                    _csv_cell(detail),
                    _csv_cell(batch["created_at"]),
                    median_cell,
                    median_labels_cell,
                    median_overlap_cell,
                ]
            )
        return out.getvalue().encode()

    def batches_print_page(self) -> bytes:
        """All batches as a clean printed sheet: the same batches
        as the home screen and CSV, no form or navigation. Archived
        batches are named with who/why outside the active count, so
        a printed copy never reads as work still open."""
        batches = self.store.list_batches()
        archived = [b for b in batches if b["archived_at"] is not None]
        active = [b for b in batches if b["archived_at"] is None]
        median_overlap_text = self._median_batch_overlap_text(batches)
        rows = (
            "".join(
                f"<tr><td>{esc(b['name'])}</td><td>{esc(b['task_type'])}</td>"
                f"<td>{b['item_count']}</td>"
                f"<td>{esc(', '.join(b['label_set']))}</td>"
                f"<td>{'archived' if b['archived_at'] else 'active'}"
                + (
                    f"<br>archived by {esc(b['archived_by'])}: "
                    f"{esc(b['archive_reason'])}"
                    if b["archived_at"]
                    else ""
                )
                + f"</td><td>{esc(b['created_at'])}</td></tr>"
                for b in batches
            )
            or '<tr><td colspan="6">No batches yet.</td></tr>'
        )
        body = (
            print_head("Printable batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to home</a>
<a href="/batches.csv">Batches CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batches</h1>
<p>Every batch as recorded on the home screen. Archived batches are
named with who archived them and why, outside the active count.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Batches {len(batches)}</td>
<td>Tasks {sum(b["item_count"] for b in batches)}</td></tr>
<tr><td>Active {len(active)}</td>
<td>Active tasks {sum(b["item_count"] for b in active)}</td></tr>
<tr><td>Archived {len(archived)}</td>
<td>Archived tasks {sum(b["item_count"] for b in archived)}</td></tr>
<tr><td>Median standing batch tasks {self._median_batch_tasks_text(batches)}</td>
<td>the middle task count of the standing batches, or the mean
of the two middle counts; archived batches stay out, and with no
standing batch it is undefined, never 0 (median definition:
NIST/SEMATECH e-Handbook 1.3.5.1); no typical batch size is set</td></tr>
<tr><td>Median labels per standing batch {self._median_batch_labels_text(batches)}</td>
<td>the middle label count of the standing batches, or the mean
of the two middle counts; archived batches stay out, and with no
standing batch it is undefined, never 0 (median definition:
NIST/SEMATECH e-Handbook 1.3.5.1); no typical label-set size is set</td></tr>
<tr><td>Median entered overlap per standing batch {median_overlap_text}</td>
<td>the middle double-labeled task count the lead entered for a
standing batch, or the mean of the two middle counts; a standing
batch with no overlap recorded yet stays out and invents no zero,
an entered 0 counts as recorded, archived batches stay out, and
with no standing batch carrying a recorded overlap it is
undefined, never 0 (median definition: NIST/SEMATECH e-Handbook
1.3.5.1); no typical overlap count is set</td></tr>
</table>
<table><tr><th>Name</th><th>Type</th><th>Tasks</th><th>Labels</th>
<th>State</th><th>Created</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    @staticmethod
    def _batch_state(batch: BatchRow) -> str:
        if batch["archived_at"]:
            return (
                f"archived: {batch['archive_reason']} "
                f"(by {batch['archived_by']} {batch['archived_at']})"
            )
        return "standing"

    def dashboard_csv(self) -> bytes:
        """Every batch as CSV: the same batches as the home screen
        and the printed sheet, one row per batch, archived batches
        named with their reason."""
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            ["batch", "type", "tasks", "labels", "project", "created", "state"]
        )
        for batch in self.store.list_batches():
            writer.writerow(
                [
                    _csv_cell(batch["name"]),
                    _csv_cell(batch["task_type"]),
                    batch["item_count"],
                    _csv_cell(", ".join(batch["label_set"])),
                    _csv_cell(batch["project_name"] or ""),
                    _csv_cell(batch["created_at"]),
                    _csv_cell(self._batch_state(batch)),
                ]
            )
        return out.getvalue().encode()

    def dashboard_print_page(self) -> bytes:
        """The home dashboard as a clean printed sheet: the same
        batches and recent import reports as the screen, no form
        or navigation. Archived batches are named with their
        reason, and the report sums cover the reports shown, named
        as such when older reports exist beyond them."""
        batches = self.store.list_batches()
        archived = sum(1 for b in batches if b["archived_at"])
        tasks = sum(b["item_count"] for b in batches)
        reports = self.store.list_import_reports(10)
        reports_total = self.store.count_import_reports()
        reports_heading = (
            f"Recent import reports (latest {len(reports)} of {reports_total})"
            if reports_total > len(reports)
            else "Recent import reports"
        )
        batch_rows = (
            "".join(
                f"<tr><td>{esc(b['name'])}</td><td>{esc(b['task_type'])}</td>"
                f"<td>{b['item_count']}</td>"
                f"<td>{esc(', '.join(b['label_set']))}</td>"
                f"<td>{esc(b['project_name'] or '')}</td>"
                f"<td>{esc(b['created_at'])}</td>"
                f"<td>{esc(self._batch_state(b))}</td></tr>"
                for b in batches
            )
            or '<tr><td colspan="7">No batches yet.</td></tr>'
        )
        report_rows = (
            "".join(
                f"<tr><td>#{r['id']}</td><td>{esc(r['batch_name'])}</td>"
                f"<td>{r['records_read']}</td><td>{r['records_imported']}</td>"
                f"<td>{r['records_rejected']}</td>"
                f"<td>{esc(r['created_at'])}</td></tr>"
                for r in reports
            )
            or '<tr><td colspan="6">No imports yet.</td></tr>'
        )
        body = (
            print_head("Printable dashboard", "56rem")
            + f"""<p class="no-print"><a href="/">Back to dashboard</a>
<a href="/dashboard.csv">Dashboard CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable dashboard</h1>
<p>Every batch as recorded, and the recent import reports the home
screen shows. Archived batches keep their reason; report sums cover
the reports shown below.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Batches {len(batches)}</td>
<td>Standing {len(batches) - archived}</td></tr>
<tr><td>Archived {archived}</td><td>Tasks {tasks}</td></tr>
<tr><td>Import reports {reports_total}</td>
<td>Shown {len(reports)}</td></tr>
<tr><td>Read {sum(r["records_read"] for r in reports)}</td>
<td>Imported {sum(r["records_imported"] for r in reports)}</td></tr>
<tr><td>Rejected {sum(r["records_rejected"] for r in reports)}</td>
<td></td></tr>
</table>
<h2>Batches</h2>
<table><tr><th>Name</th><th>Type</th><th>Tasks</th><th>Labels</th>
<th>Project</th><th>Created</th><th>State</th></tr>{batch_rows}</table>
<h2>{esc(reports_heading)}</h2>
<table><tr><th>Report</th><th>Batch name</th><th>Read</th>
<th>Imported</th><th>Rejected</th><th>When</th></tr>{report_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
