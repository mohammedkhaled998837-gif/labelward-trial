"""Month screen, its print view, and its CSV."""

import io
from typing import TYPE_CHECKING

from ..csv_writer import csv_writer
from ..store_common import StoreError, _csv_cell
from ..store_periods_month_types import AgreementSummaryRow, MonthRow
from ..store_periods_split import SplitRow
from ..store_quality_agreement import AgreementRow
from .common import PagesShellContract, esc, rate
from .periods_types import PeriodsStore
from .print_style import PRINT_SIGN_FOOTER, print_head


def _median_csv_text(median: float | None) -> str:
    return "" if median is None else f"{median:.2f}"


def _median_submitted_sentence(month: MonthRow) -> str:
    median = month["median_submitted_per_labeler"]
    text = "undefined" if median is None else f"{median:.2f}"
    return (
        f"Median submitted per labeler: {text} (the middle "
        "submitted count among this period's labeler rows, the "
        "mean of the two middle counts for an even labeler "
        "count, each labeler weighted equally including one who "
        "submitted none, after the NIST/SEMATECH e-Handbook of "
        "Statistical Methods, 1.3.5.1 Measures of Location; "
        "undefined with no labeler row in the period, and no "
        "typical submitted count is set)."
    )


class PeriodsMonthPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> PeriodsStore: ...

        # Provided by DashboardPagesMixin / BatchesQualityPagesMixin /
        # BatchesItemPagesMixin / ProjectsPagesMixin in the App MRO.

        def _agreement_html(
            self,
            title: str,
            agreement: AgreementRow | AgreementSummaryRow,
            anchor: bool = False,
        ) -> str: ...

        def _project_split_html(self, split: list[SplitRow] | None) -> str: ...

    def month_page(
        self,
        start: str = "",
        end: str = "",
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        body = f"""
        <p>Choose the period. A batch belongs to it by its creation
        date; no period is assumed. Totals are the sum of the batch
        rows, so the month reconciles with the batches.</p>
        <form method="get" action="/month">
        <label>Start <input name="start" type="date"
        value="{esc(start)}" required></label>
        <label>End <input name="end" type="date"
        value="{esc(end)}" required></label>
        <button type="submit">Show the month</button></form>
        """
        if start and end:
            try:
                month = self.store.month(start, end)
            except StoreError as exc:
                return self.page("Month", body, message, str(exc))
            totals = month["totals"]
            median_text = (
                "undefined"
                if month["median_batch_finals"] is None
                else f"{month['median_batch_finals']:.2f}"
            )
            unlabeled_text = (
                "undefined"
                if month["median_batch_unlabeled"] is None
                else f"{month['median_batch_unlabeled']:.2f}"
            )
            batch_rows = (
                "".join(
                    f'<tr><td><a href="/batch/{b["batch_id"]}">'
                    f"{esc(b['name'])}</a></td><td>{esc(b['task_type'])}</td>"
                    f"<td>{b['imported']}</td><td>{b['delivered']}</td>"
                    f"<td>{b['ready']}</td><td>{b['excluded']}</td>"
                    f"<td>{b['unlabeled']}</td>"
                    f"<td>{b['final_total']}</td><td>{b['delivery_versions']}</td>"
                    f"<td>{b['rework_sent_back']} sent, "
                    f"{b['rework_reworked']} reworked, "
                    f"{b['rework_still_open']} open</td></tr>"
                    for b in month["batches"]
                )
                or '<tr><td colspan="10">No batches created in this period.</td></tr>'
            )
            people_rows = ""
            for person in month["per_labeler"]:
                standing = person["status"]
                if person["status"] == "left":
                    standing = (
                        f"left {esc(person['left_at'])}: {esc(person['left_reason'])}"
                    )
                matched_original = rate(
                    person["matched_final_original"],
                    person["compared_final_original"],
                )
                matched_current = rate(
                    person["matched_final"], person["compared_final"]
                )
                people_rows += (
                    f"<tr><td>{esc(person['name'])}</td>"
                    f"<td>{standing}</td><td>{person['batches']}</td>"
                    f"<td>{person['assignments']}</td>"
                    f"<td>{person['submitted']}</td>"
                    f"<td>{matched_original}</td>"
                    f"<td>{matched_current}</td>"
                    f"<td>{person['cancelled']}</td>"
                    f"<td>{person['rework_sent_back']} sent, "
                    f"{person['rework_reworked']} reworked, "
                    f"{person['rework_still_open']} open</td></tr>"
                )
            pooled_html = ""
            if month["pooled_note"]:
                pooled_html += f"<p>{esc(month['pooled_note'])}</p>"
            pooled = month["pooled"]
            pooled_original = month["pooled_original"]
            if pooled is not None and pooled_original is not None:
                pooled_html += self._agreement_html(
                    "Pooled agreement — original answers", pooled_original
                )
                pooled_html += self._agreement_html(
                    "Pooled agreement — current answers", pooled
                )
            body += f"""
            <h2>{esc(start)} to {esc(end)}</h2>
            <p>Imported {totals["imported"]} = delivered {totals["delivered"]} + ready {
                totals["ready"]
            } + excluded {totals["excluded"]} + unlabeled {totals["unlabeled"]}. Finals
            {totals["final_total"]} (agreed
            {totals["final_counts"].get("agreed", 0)}, adjudicated
            {totals["final_counts"].get("adjudicated", 0)},
            single-labeled
            {totals["final_counts"].get("single-labeled", 0)}).
            Delivery versions recorded: {totals["delivery_versions"]}.
            Median finals per batch: {median_text} (the middle batch
            final count, the
            mean of the two middle counts for an even batch count, each
            batch weighted equally including one holding no finals, after
            the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
            Measures of Location; undefined with no batch in the period,
            and no typical batch size is set).
            Median unlabeled per batch: {unlabeled_text} (the middle
            batch unlabeled count,
            the mean of the two middle counts for an even batch count,
            each batch weighted equally including one holding none,
            after the same 1.3.5.1; undefined with no batch in the
            period, and no typical unlabeled count is set). Send-backs:
            {totals["rework_sent_back"]} sent,
            {totals["rework_reworked"]} reworked,
            {totals["rework_still_open"]} still open.</p>
            <p><a href="/month/report.md?start={esc(start)}&amp;end={esc(end)}">
            Download monthly report (Markdown)</a> ·
            <a href="/month/report.json?start={esc(start)}&amp;end={esc(end)}">
            Download monthly report (JSON)</a> ·
            <a href="/month/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month sheet</a> ·
            <a href="/month.csv?start={esc(start)}&amp;end={esc(end)}">
            Download month CSV</a> ·
            <a href="/month/batches/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month batches</a> ·
            <a href="/month/batches.csv?start={esc(start)}&amp;end={esc(end)}">
            Month batches (CSV)</a></p>
            <table><tr><th>Batch</th><th>Type</th><th>Imported</th>
            <th>Delivered</th><th>Ready</th><th>Excluded</th><th>Unlabeled</th>
            <th>Finals</th><th>Delivery versions</th><th>Send-backs</th></tr>
            {batch_rows}</table>
            <h2>Corrections to delivered finals</h2>
            <p>Then -&gt; now (delta) for final labels: {
                esc(
                    ", ".join(
                        f"{label} "
                        + str(month["totals_then"]["per_label_final"].get(label, 0))
                        + f" -> {count} "
                        f"({month['totals_delta']['per_label_final'].get(label, 0):+d})"
                        for label, count in sorted(totals["per_label_final"].items())
                    )
                    or "none"
                )
            }. Old reports are never silently restated.</p>
            <ul>{
                "".join(
                    f"<li>{esc(c['batch_name'])} task "
                    f"{esc(c['external_id'])}: "
                    + esc(
                        c["previous_label"]
                        or self._boxes_text(c["previous_annotations"])
                    )
                    + " "
                    f"({esc(c['previous_provenance'])}) -&gt; "
                    f"{esc(c['new_label'] or self._boxes_text(c['new_annotations']))} "
                    f"(adjudicated), version {c['previous_version_no']} "
                    f"-&gt; {c['version_no']}, {esc(c['status'])}; new "
                    f"fact: {esc(c['new_fact'])}</li>"
                    for c in month.get("corrections", [])
                )
                or "<li>No delivered final was corrected.</li>"
            }</ul>
            <p><a href="/month/corrections/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month corrections</a> ·
            <a href="/month/corrections.csv?start={esc(start)}&amp;end={esc(end)}">
            Month corrections (CSV)</a></p>
            {pooled_html}
            <p><a href="/month/pooled/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month pooled agreement</a> ·
            <a href="/month/pooled.csv?start={esc(start)}&amp;end={esc(end)}">
            Month pooled agreement (CSV)</a></p>
            {self._project_split_html(month.get("project_split"))}
            <p><a href="/month/projects/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month projects</a> ·
            <a href="/month/projects.csv?start={esc(start)}&amp;end={esc(end)}">
            Month projects (CSV)</a></p>
            <h2>Labelers</h2>
            <p>{_median_submitted_sentence(month)}</p>
            <table><tr><th>Labeler</th><th>Standing</th><th>Batches</th>
            <th>Assignments</th><th>Submitted</th>
            <th>Match final (original)</th><th>Match final (current)</th>
            <th>Cancelled</th><th>Send-backs</th></tr>
            {
                people_rows
                or '<tr><td colspan="9">No labeler worked in this period.</td></tr>'
            }
            </table>
            <p><a href="/month/labelers/print?start={esc(start)}&amp;end={esc(end)}">
            Printable month labelers</a> ·
            <a href="/month/labelers.csv?start={esc(start)}&amp;end={esc(end)}">
            Month labelers (CSV)</a></p>
            """
        return self.page("Month", body, message, error)

    def month_print_page(self, start: str = "", end: str = "") -> bytes:
        """The month as a clean printed sheet: same store.month as
        the screen and the Markdown/JSON report, no form. The lead
        chooses the period; none is assumed (StoreError names it)."""
        month = self.store.month(start, end)
        totals = month["totals"]
        median_text = (
            "undefined"
            if month["median_batch_finals"] is None
            else f"{month['median_batch_finals']:.2f}"
        )
        unlabeled_text = (
            "undefined"
            if month["median_batch_unlabeled"] is None
            else f"{month['median_batch_unlabeled']:.2f}"
        )
        batch_rows = (
            "".join(
                f"<tr><td>{esc(b['name'])}</td><td>{esc(b['task_type'])}</td>"
                f"<td>{b['imported']}</td><td>{b['delivered']}</td>"
                f"<td>{b['ready']}</td><td>{b['excluded']}</td>"
                f"<td>{b['unlabeled']}</td>"
                f"<td>{b['final_total']}</td><td>{b['delivery_versions']}</td>"
                f"<td>{b['rework_sent_back']} sent, "
                f"{b['rework_reworked']} reworked, "
                f"{b['rework_still_open']} open</td></tr>"
                for b in month["batches"]
            )
            or '<tr><td colspan="10">No batches created in this period.</td></tr>'
        )
        people_rows = ""
        for person in month["per_labeler"]:
            standing = person["status"]
            if person["status"] == "left":
                standing = (
                    f"left {esc(person['left_at'])}: {esc(person['left_reason'])}"
                )
            people_rows += (
                f"<tr><td>{esc(person['name'])}</td>"
                f"<td>{standing}</td><td>{person['batches']}</td>"
                f"<td>{person['assignments']}</td>"
                f"<td>{person['submitted']}</td>"
                "<td>"
                + rate(
                    person["matched_final_original"],
                    person["compared_final_original"],
                )
                + "</td>"
                "<td>"
                + rate(person["matched_final"], person["compared_final"])
                + "</td>"
                f"<td>{person['cancelled']}</td>"
                f"<td>{person['rework_sent_back']} sent, "
                f"{person['rework_reworked']} reworked, "
                f"{person['rework_still_open']} open</td></tr>"
            )
        pooled_html = ""
        if month["pooled_note"]:
            pooled_html += f"<p>{esc(month['pooled_note'])}</p>"
        pooled = month["pooled"]
        pooled_original = month["pooled_original"]
        if pooled is not None and pooled_original is not None:
            pooled_html += self._agreement_html(
                "Pooled agreement — original answers", pooled_original
            )
            pooled_html += self._agreement_html(
                "Pooled agreement — current answers", pooled
            )
        body = (
            print_head(f"Month {esc(start)} to {esc(end)}", "56rem")
            + f"""\
<p class="no-print"><a href="/month?start={esc(start)}&amp;end={esc(end)}">
Back to month</a>
<a href="/month/report.md?start={esc(start)}&amp;end={esc(end)}">
Download monthly report (Markdown)</a>
<a href="/month.csv?start={esc(start)}&amp;end={esc(end)}">
Download month CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable month — {esc(start)} to {esc(end)}</h1>
<p>A batch belongs to the period by its creation date; totals are
the plain sum of the batch rows. Imported {totals["imported"]} =
delivered {totals["delivered"]} + ready {totals["ready"]} +
excluded {totals["excluded"]} +
unlabeled {totals["unlabeled"]}. Finals {totals["final_total"]}
(agreed {totals["final_counts"].get("agreed", 0)}, adjudicated
{totals["final_counts"].get("adjudicated", 0)}, single-labeled
{totals["final_counts"].get("single-labeled", 0)}). Delivery versions
recorded: {totals["delivery_versions"]}.
Median finals per batch: {median_text} (the middle batch final
count, the mean of the two
middle counts for an even batch count, each batch weighted equally
including one holding no finals, after the NIST/SEMATECH e-Handbook
of Statistical Methods, 1.3.5.1 Measures of Location; undefined
with no batch in the period, and no typical batch size is set).
Median unlabeled per batch: {unlabeled_text} (the middle batch
unlabeled count, the mean of the two middle counts for an even
batch count, each batch weighted equally including one holding
none, after the same 1.3.5.1; undefined with no batch in the
period, and no typical unlabeled count is set).
Send-backs:
{totals["rework_sent_back"]} sent, {totals["rework_reworked"]}
reworked, {totals["rework_still_open"]} still open.</p>
<table><tr><th>Batch</th><th>Type</th><th>Imported</th>
<th>Delivered</th><th>Ready</th><th>Excluded</th><th>Unlabeled</th>
<th>Finals</th><th>Delivery versions</th><th>Send-backs</th></tr>
{batch_rows}</table>
{pooled_html}
<h2>Labelers</h2>
<p>{_median_submitted_sentence(month)}</p>
<table><tr><th>Labeler</th><th>Standing</th><th>Batches</th>
<th>Assignments</th><th>Submitted</th>
<th>Match final (original)</th><th>Match final (current)</th>
<th>Cancelled</th><th>Send-backs</th></tr>
{people_rows or '<tr><td colspan="9">No labeler worked in this period.</td></tr>'}
</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def month_csv(self, start: str = "", end: str = "") -> str:
        """The chosen period as CSV: total, batch and labeler rows
        from the same store.month as the screen, the printable
        sheet and the Markdown/JSON report, formula cells escaped.
        No period is assumed (StoreError names it)."""
        month = self.store.month(start, end)
        totals = month["totals"]
        median_text = _median_csv_text(month["median_batch_finals"])
        unlabeled_text = _median_csv_text(month["median_batch_unlabeled"])
        submitted_median_text = _median_csv_text(month["median_submitted_per_labeler"])
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "start",
                "end",
                "section",
                "name",
                "task_type",
                "standing",
                "imported",
                "delivered",
                "ready",
                "excluded",
                "unlabeled",
                "finals",
                "delivery_versions",
                "batches",
                "assignments",
                "submitted",
                "match_final_original",
                "match_final_current",
                "cancelled",
                "rework_sent_back",
                "rework_reworked",
                "rework_still_open",
                "median_batch_finals",
                "median_batch_unlabeled",
                "median_submitted_per_labeler",
            ]
        )
        writer.writerow(
            [
                start,
                end,
                "total",
                "all batches",
                "",
                "",
                totals["imported"],
                totals["delivered"],
                totals["ready"],
                totals["excluded"],
                totals["unlabeled"],
                totals["final_total"],
                totals["delivery_versions"],
                "",
                "",
                "",
                "",
                "",
                "",
                totals["rework_sent_back"],
                totals["rework_reworked"],
                totals["rework_still_open"],
                median_text,
                unlabeled_text,
                submitted_median_text,
            ]
        )
        for b in month["batches"]:
            writer.writerow(
                [
                    start,
                    end,
                    "batch",
                    _csv_cell(b["name"]),
                    _csv_cell(b["task_type"]),
                    "",
                    b["imported"],
                    b["delivered"],
                    b["ready"],
                    b["excluded"],
                    b["unlabeled"],
                    b["final_total"],
                    b["delivery_versions"],
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    b["rework_sent_back"],
                    b["rework_reworked"],
                    b["rework_still_open"],
                    median_text,
                    unlabeled_text,
                    submitted_median_text,
                ]
            )
        for person in month["per_labeler"]:
            standing = person["status"]
            if person["status"] == "left":
                standing = f"left {person['left_at']}: {person['left_reason']}"
            writer.writerow(
                [
                    start,
                    end,
                    "labeler",
                    _csv_cell(person["name"]),
                    "",
                    _csv_cell(standing),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    person["batches"],
                    person["assignments"],
                    person["submitted"],
                    rate(
                        person["matched_final_original"],
                        person["compared_final_original"],
                    ),
                    rate(person["matched_final"], person["compared_final"]),
                    person["cancelled"],
                    person["rework_sent_back"],
                    person["rework_reworked"],
                    person["rework_still_open"],
                    median_text,
                    unlabeled_text,
                    submitted_median_text,
                ]
            )
        return out.getvalue()
