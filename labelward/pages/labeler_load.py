"""Labeler load screen: open load vs capacity the lead declares."""

from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..labeler_load import LoadReport
from ..store_common import StoreError
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class LabelerLoadStore(Protocol):
    """The store surface the labeler load page uses."""

    def labeler_load(self, capacities_text: str | None = None) -> LoadReport: ...


class LabelerLoadPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelerLoadStore: ...

    def labeler_load_page(
        self,
        capacities_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        form = f"""
        <p>Open load per labeler — pending plus rework assignments
        across every live batch — against a capacity
        <strong>you</strong> declare, one
        <code>labeler=capacity</code> line per labeler. There is
        no default or sourced capacity, so nobody is judged
        before you declare one, and a labeler with no line stays
        visible as no capacity declared, utilization undefined,
        never 0. Each labeler's share of the total open load is
        shown beside utilization, undefined when nothing is open,
        with no target share assumed. The median open load across
        the roster labelers (the middle open load, the mean of the
        two middle values for an even count, after the
        NIST/SEMATECH e-Handbook 1.3.5.1 Measures of Location) is
        named beside the totals; an empty roster is undefined,
        never 0, and no typical-load target is assumed. Submitted
        and cancelled work
        is not load; gold and excluded tasks never enter.</p>
        <form method="get" action="/labeler-load">
        <p><label>Capacities, one labeler=capacity per line<br>
        <textarea name="capacities" rows="4" cols="32">{
            esc(capacities_text or "")
        }</textarea></label></p>
        <p><button type="submit">Compare load</button></p></form>
        """
        try:
            report = self.store.labeler_load(capacities_text)
        except StoreError as exc:
            return self.page("Labeler load", form, message, error or str(exc))
        rows = ""
        for row in report["rows"]:
            utilization = (
                "undefined"
                if row["utilization_percent"] is None
                else f"{row['utilization_percent']:.2f}"
            )
            share = (
                "undefined"
                if row["share_of_open_load_percent"] is None
                else f"{row['share_of_open_load_percent']:.2f}"
            )
            rows += (
                f"<tr><td>{esc(row['labeler'])}</td>"
                f"<td>{row['pending']}</td><td>{row['rework']}</td>"
                f"<td>{row['open']}</td>"
                f"<td>{'' if row['capacity'] is None else row['capacity']}</td>"
                f"<td>{'' if row['headroom'] is None else row['headroom']}</td>"
                f"<td>{utilization}</td><td>{share}</td>"
                f"<td>{esc(row['status'])}</td></tr>"
            )
        download = ""
        if report["capacities_entered"]:
            query = urlencode({"capacities": capacities_text or ""})
            download = (
                f'<p><a href="/labeler-load.csv?{query}">'
                "Download labeler load (CSV)</a> "
                f'<a href="/labeler-load/print?{query}">'
                "Printable labeler load</a></p>"
            )
        body = (
            form
            + f"""
        <p>{report["open_total"]} open assignments across all
        labelers; declared capacity {report["capacity_total"]},
        headroom {report["headroom_total"]},
        {report["over_count"]} over; median open load {
                "undefined"
                if report["median_open_load"] is None
                else f"{report['median_open_load']:.2f}"
            } across {len(report["rows"])} roster labelers. Open
        assignments left in archived batches:
        {report["archived_open"]} (named here, never counted as
        load).</p>
        <table><tr><th>Labeler</th><th>Pending</th><th>Rework</th>
        <th>Open</th><th>Capacity</th><th>Headroom</th>
        <th>Utilization %</th><th>Share of open load %</th><th>Status</th></tr>
        {rows}</table>
        {download}
        """
        )
        return self.page("Labeler load", body, message, error)

    def labeler_load_print_page(self, capacities_text: str | None = None) -> bytes:
        """The load comparison as a clean printed sheet: same report
        as the screen and CSV, no form or navigation. Without
        declared capacities it refuses by name, like the CSV."""
        report = self.store.labeler_load(capacities_text)
        if not report["capacities_entered"]:
            raise StoreError(
                "declare capacities first (labeler=capacity lines); "
                "there is no default and nothing was printed"
            )
        rows = ""
        for row in report["rows"]:
            utilization = (
                "undefined"
                if row["utilization_percent"] is None
                else f"{row['utilization_percent']:.2f}"
            )
            share = (
                "undefined"
                if row["share_of_open_load_percent"] is None
                else f"{row['share_of_open_load_percent']:.2f}"
            )
            rows += (
                f"<tr><td>{esc(row['labeler'])}</td>"
                f"<td>{row['pending']}</td><td>{row['rework']}</td>"
                f"<td>{row['open']}</td>"
                f"<td>{'' if row['capacity'] is None else row['capacity']}</td>"
                f"<td>{'' if row['headroom'] is None else row['headroom']}</td>"
                f"<td>{utilization}</td><td>{share}</td>"
                f"<td>{esc(row['status'])}</td></tr>"
            )
        query = urlencode({"capacities": capacities_text or ""})
        body = (
            print_head("Labeler load", "56rem")
            + f"""<p class="no-print"><a href="/labeler-load?{query}">
Back to labeler load</a>
<a href="/labeler-load.csv?{query}">
Download labeler load (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Labeler load</h1>
<p>Open load per labeler — pending plus rework assignments across
every live batch — against the capacity the lead declared. There
is no default or sourced capacity; a labeler with no declared line
stays visible as no capacity declared, utilization undefined,
never 0. Each labeler's share of the total open load is shown
beside utilization, undefined when nothing is open, with no
target share assumed. The median open load across the roster
labelers (the middle open load, the mean of the two middle
values for an even count, after the NIST/SEMATECH e-Handbook
1.3.5.1 Measures of Location) is named beside the totals; an
empty roster is undefined, never 0, and no typical-load target
is assumed. Submitted and cancelled work is not load;
gold and excluded tasks never enter.</p>
<p>{report["open_total"]} open assignments across all labelers;
declared capacity {report["capacity_total"]},
headroom {report["headroom_total"]}, {report["over_count"]} over;
median open load {
                "undefined"
                if report["median_open_load"] is None
                else f"{report['median_open_load']:.2f}"
            } across {len(report["rows"])} roster labelers.
Open assignments left in archived batches: {report["archived_open"]}
(named here, never counted as load).</p>
<table><tr><th>Labeler</th><th>Pending</th><th>Rework</th>
<th>Open</th><th>Capacity</th><th>Headroom</th>
<th>Utilization %</th><th>Share of open load %</th><th>Status</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
