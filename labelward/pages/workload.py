"""Workload screen: assigned vs completed per labeler, all batches."""

from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..store_common import StoreError
from ..workload import WorkloadReport
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class WorkloadStore(Protocol):
    """The store surface the workload page uses."""

    def labeler_workload(
        self, start_text: str | None, end_text: str | None
    ) -> WorkloadReport: ...


def _percent_text(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _summary_text(report: WorkloadReport) -> str:
    return (
        f"{report['assigned']} assigned, {report['completed']} "
        "completed across all labelers; overall completion "
        f"{_percent_text(report['completion_percent'])}%, "
        "median labeler completion "
        f"{_percent_text(report['median_labeler_completion_percent'])}% "
        f"over {report['median_labeler_completion_labelers']} "
        "labeler(s) with assignments in the range (the middle "
        "per-labeler percent, Hyndman and Fan 1996 type 7 at "
        "p = 0.5; a labeler with no assignments stays out)."
    )


class WorkloadPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> WorkloadStore: ...

    def workload_page(
        self,
        start_text: str | None = None,
        end_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        form = f"""
        <p>Assigned vs completed work per labeler across every
        batch, for the assignments created in a date range
        <strong>you</strong> declare. There is no default range,
        so nothing is counted before you declare it. Completed
        means the assignment's current status is submitted;
        pending, rework, and cancelled name the rest. A labeler
        with no assignments in the range is undefined, never 0.
        Overall completion pools every assignment; median labeler
        completion beside it is the middle per-labeler percent
        over labelers with assignments, so one large load cannot
        hide the typical labeler. Gold and excluded tasks never
        enter.</p>
        <form method="get" action="/workload">
        <p><label>From <input type="date" name="from"
        value="{esc(start_text or "")}"></label>
        <label>To <input type="date" name="to"
        value="{esc(end_text or "")}"></label>
        <button type="submit">Show workload</button></p></form>
        """
        if start_text is None and end_text is None:
            return self.page("Labeler workload", form, message, error)
        try:
            report = self.store.labeler_workload(start_text, end_text)
        except StoreError as exc:
            return self.page("Labeler workload", form, message, error or str(exc))
        rows = ""
        for row in report["rows"]:
            rows += (
                f"<tr><td>{esc(row['labeler'])}</td>"
                f"<td>all batches</td><td>{row['assigned']}</td>"
                f"<td>{row['completed']}</td><td>{row['pending']}</td>"
                f"<td>{row['rework']}</td><td>{row['cancelled']}</td>"
                f"<td>{_percent_text(row['completion_percent'])}</td></tr>"
            )
            for batch in row["batches"]:
                rows += (
                    f"<tr><td></td><td>{esc(batch['batch'])}</td>"
                    f"<td>{batch['assigned']}</td>"
                    f"<td>{batch['completed']}</td>"
                    f"<td>{batch['pending']}</td>"
                    f"<td>{batch['rework']}</td>"
                    f"<td>{batch['cancelled']}</td>"
                    f"<td>{_percent_text(batch['completion_percent'])}"
                    "</td></tr>"
                )
        query = urlencode({"from": report["start"], "to": report["end"]})
        body = (
            form
            + f"""
        <p>{esc(report["start"])} to {esc(report["end"])}:
        {_summary_text(report)}</p>
        <table><tr><th>Labeler</th><th>Batch</th><th>Assigned</th>
        <th>Completed</th><th>Pending</th><th>Rework</th>
        <th>Cancelled</th><th>Completion %</th></tr>
        {rows}</table>
        <p><a href="/workload.csv?{query}">Download workload (CSV)</a>
        <a href="/workload/print?{query}">Printable workload</a></p>
        """
        )
        return self.page("Labeler workload", body, message, error)

    def workload_print_page(
        self, start_text: str | None = None, end_text: str | None = None
    ) -> bytes:
        """The workload report as a clean printed sheet: same report
        as the screen and CSV, no form or navigation. Without a
        declared range it refuses by name, like the CSV."""
        report = self.store.labeler_workload(start_text, end_text)
        rows = ""
        for row in report["rows"]:
            rows += (
                f"<tr><td>{esc(row['labeler'])}</td>"
                f"<td>all batches</td><td>{row['assigned']}</td>"
                f"<td>{row['completed']}</td><td>{row['pending']}</td>"
                f"<td>{row['rework']}</td><td>{row['cancelled']}</td>"
                f"<td>{_percent_text(row['completion_percent'])}</td></tr>"
            )
            for batch in row["batches"]:
                rows += (
                    f"<tr><td></td><td>{esc(batch['batch'])}</td>"
                    f"<td>{batch['assigned']}</td>"
                    f"<td>{batch['completed']}</td>"
                    f"<td>{batch['pending']}</td>"
                    f"<td>{batch['rework']}</td>"
                    f"<td>{batch['cancelled']}</td>"
                    f"<td>{_percent_text(batch['completion_percent'])}"
                    "</td></tr>"
                )
        query = urlencode({"from": report["start"], "to": report["end"]})
        body = (
            print_head("Labeler workload", "56rem")
            + f"""<p class="no-print"><a href="/workload?{query}">
Back to labeler workload</a>
<a href="/workload.csv?{query}">
Download workload (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Labeler workload</h1>
<p>Assigned vs completed work per labeler across every batch, for
the assignments created in the date range the lead declared.
There is no default range and no sourced workload target, so no
verdict is computed. Completed means the assignment's current
status is submitted; pending, rework, and cancelled name the
rest. A labeler with no assignments in the range is undefined,
never 0. Overall completion pools every assignment; median
labeler completion beside it is the middle per-labeler percent
over labelers with assignments. Gold and excluded tasks never
enter.</p>
<p>{esc(report["start"])} to {esc(report["end"])}:
{_summary_text(report)}</p>
<table><tr><th>Labeler</th><th>Batch</th><th>Assigned</th>
<th>Completed</th><th>Pending</th><th>Rework</th>
<th>Cancelled</th><th>Completion %</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
