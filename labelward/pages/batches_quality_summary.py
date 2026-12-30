"""Error-cause trend and per-labeler quality screens for a batch."""

from ..error_trend import ErrorTrendReport, TrendWeekRow
from ..store_common import (
    DETECTION_FINAL_MATCH_NOTE,
    StoreError,
)
from ..store_quality_agreement import LabelerProfileRow
from .batches_quality_common import (
    BatchesQualityBaseMixin,
)
from .common import esc, rate
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


def week_cells(report: ErrorTrendReport, week: TrendWeekRow) -> str:
    """Count and share of the week's dated errors per cause; a
    cause absent that week is a real 0 (0.00%)."""
    shares = {row["cause"]: row for row in week["causes"]}
    cells = ""
    for cause in report["causes"]:
        row = shares.get(cause)
        if row is None:
            cells += "<td>0 (0.00%)</td>"
        else:
            cells += f"<td>{row['count']} ({row['week_share_percent']:.2f}%)</td>"
    return cells


def median_weekly_text(report: ErrorTrendReport) -> str:
    """Median listed-week total, shared by screen and print."""
    median = report["median_weekly_errors"]
    value = "undefined" if median is None else f"{median:.2f}"
    return (
        f"Median weekly dated errors {value} (the middle "
        "listed-week total, or the mean of the two middle totals "
        "for an even count of listed weeks; NIST/SEMATECH "
        "e-Handbook 1.3.5.1). Only weeks with dated errors are "
        "listed, so an unlisted calendar week is not counted as "
        "a zero week, and errors with no adjudication date stay "
        "out; no weekly-error target is applied."
    )


def pareto_table(report: ErrorTrendReport) -> str:
    """Causes ranked largest first with share and cumulative
    percent of the dated errors (Pareto chart, Juran & De Feo,
    Juran's Quality Handbook). No 80/20 cutoff is applied."""
    concentration = report["cause_concentration"]
    concentration_text = (
        "undefined, because there are no dated errors yet"
        if concentration is None
        else f"{concentration:.4f}"
    )
    rows = "".join(
        f"<tr><td>{esc(row['cause'])}</td><td>{row['count']}</td>"
        f"<td>{row['share_percent']:.2f}%</td>"
        f"<td>{row['cumulative_percent']:.2f}%</td></tr>"
        for row in report["pareto"]
    )
    if not rows:
        rows = (
            '<tr><td colspan="4">No dated adjudicated error yet, '
            "so no ranking.</td></tr>"
        )
    return (
        "<h2>Causes ranked (Pareto)</h2>"
        "<p>Every cause over the dated errors, largest first, with "
        "its share percent and the cumulative percent (Pareto "
        "chart, Juran &amp; De Feo, <em>Juran's Quality "
        "Handbook</em>). Errors with no adjudication date are not "
        "in the denominator. No 80/20 cutoff or vital-few verdict "
        "is applied; the ranking only shows where the errors "
        "concentrate. The concentration of the dated errors over "
        "causes (Herfindahl-Hirschman index, the sum of the "
        "squared cause shares as fractions, 0 to 1; Herfindahl "
        "1950, Hirschman 1945) is "
        f"<strong>{concentration_text}</strong>; no "
        "concentrated/not-concentrated band is applied.</p>"
        "<table><tr><th>Cause</th><th>Errors</th>"
        "<th>Share</th><th>Cumulative</th></tr>"
        f"{rows}</table>"
    )


class BatchesQualitySummaryPagesMixin(BatchesQualityBaseMixin):
    def error_trend_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        intro = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Recorded error causes week by week. An error is an
        original answer that differs from the final label; its cause
        is the one recorded for that labeler's pattern on the
        Repeated errors page, and an error with no recorded cause
        counts as <strong>uncategorised</strong>, named. Each error
        is dated by its adjudication: the ISO week (Monday start)
        of the day the adjudication was recorded. Errors with no
        adjudication date are counted beside the weeks, never
        guessed into one. Excluded and gold tasks never enter. Each
        cell is the count and that cause's share percent of the
        week's dated errors.</p>
        """
        try:
            report = self.store.error_cause_trend(batch_id)
        except StoreError as exc:
            return self.page(
                f"Error-cause trend — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        header = "".join(f"<th>{esc(cause)}</th>" for cause in report["causes"])
        rows = ""
        for week in report["weeks"]:
            rows += (
                f"<tr><td>{esc(week['week'])}</td>"
                f"<td>{esc(week['week_start'])}</td>{week_cells(report, week)}"
                f"<td>{week['total']}</td></tr>"
            )
        if not rows:
            rows = (
                f'<tr><td colspan="{3 + len(report["causes"])}">'
                "No adjudicated error yet.</td></tr>"
            )
        body = (
            intro + f"<p>{report['total_errors']} adjudicated errors in "
            f"{len(report['weeks'])} weeks; "
            f"{report['uncategorised']} uncategorised; "
            f"{report['not_dated']} with no adjudication date. "
            f"{median_weekly_text(report)}</p>"
            + f'<p><a href="/batch/{batch_id}/error-trend.csv">'
            "Download CSV</a> (one row per week and cause), or open the "
            f'<a href="/batch/{batch_id}/error-trend/print">'
            "Printable error-cause trend</a> sheet.</p>"
            "<table><tr><th>ISO week</th><th>Week starts</th>"
            f"{header}<th>Total</th></tr>{rows}</table>" + pareto_table(report)
        )
        return self.page(f"Error-cause trend — {batch['name']}", body, message, error)

    def error_trend_print_page(self, batch_id: int) -> bytes | None:
        """The trend as a clean printed sheet: the same report as
        the screen and CSV, no form or navigation. A detection
        batch raises StoreError, refused by name like the CSV."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.error_cause_trend(batch_id)
        header = "".join(f"<th>{esc(cause)}</th>" for cause in report["causes"])
        rows = ""
        totals = {cause: 0 for cause in report["causes"]}
        for week in report["weeks"]:
            counts = {row["cause"]: row["count"] for row in week["causes"]}
            for cause, count in counts.items():
                totals[cause] = totals.get(cause, 0) + count
            rows += (
                f"<tr><td>{esc(week['week'])}</td>"
                f"<td>{esc(week['week_start'])}</td>{week_cells(report, week)}"
                f"<td>{week['total']}</td></tr>"
            )
        if not rows:
            rows = (
                f'<tr><td colspan="{3 + len(report["causes"])}">'
                "No adjudicated error yet.</td></tr>"
            )
        total_cells = "".join(f"<td>{totals[cause]}</td>" for cause in report["causes"])
        archived = archived_print_note(batch["archived_at"])
        summary = (
            f"{report['total_errors']} adjudicated errors in "
            f"{len(report['weeks'])} weeks; {report['uncategorised']} "
            f"uncategorised; {report['not_dated']} with no adjudication date. "
            f"{median_weekly_text(report)}"
        )
        body = (
            print_head(f"""Error-cause trend: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/error-trend">
Back to Error-cause trend</a>
<a href="/batch/{batch_id}/error-trend.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable error-cause trend</h1>
<p>Batch {esc(batch["name"])}.{archived} {summary}
An error is an original answer that differs from the final label;
its cause is the one recorded for that labeler's pattern on the
Repeated errors page, and an error with no recorded cause counts
as uncategorised, named. Each error is dated by its adjudication:
the ISO week (Monday start) of the day the adjudication was
recorded. Errors with no adjudication date are counted beside the
weeks, never guessed into one. Excluded and gold tasks never
enter. Each cell is the count and that cause's share percent
of the week's dated errors.</p>
<table><tr><th>ISO week</th><th>Week starts</th>{header}
<th>Total</th></tr>{rows}
<tr><th>All weeks</th><td></td>{total_cells}
<td>{report["total_errors"]}</td></tr></table>
"""
            + pareto_table(report)
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def quality_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)

        detection = batch["task_type"] == "detection"

        def profile_html(title: str, profiles: list[LabelerProfileRow]) -> str:
            rows = ""
            for p in profiles:
                if detection:
                    confusion = (
                        f"{DETECTION_FINAL_MATCH_NOTE}; "
                        f"Final box sets decided: "
                        f"{quality['final_box_sets_decided']}"
                    )
                    match = (
                        f"{DETECTION_FINAL_MATCH_NOTE}; "
                        f"Final box sets decided: "
                        f"{quality['final_box_sets_decided']}"
                    )
                else:
                    confusion = (
                        "; ".join(
                            f"chose {c['chose']} x{c['count']} when "
                            f"final was {c['final']}"
                            for c in p["confusion"]
                        )
                        or "no errors against final labels"
                    )
                    match = (
                        rate(p["matched_final"], p["compared_with_final"])
                        if p["compared_with_final"]
                        else "no final labels to compare against yet"
                    )
                errors = "".join(
                    f'<li>Task <a href="/item/{e["item_id"]}">'
                    f"{esc(e['external_id'])}</a>: chose {esc(e['chose'])}, "
                    f"final {esc(e['final'])} ({esc(e['provenance'])})</li>"
                    for e in p["errors"]
                )
                rows += (
                    f"<tr><td>{esc(p['name'])}</td><td>{p['submitted']}</td>"
                    f"<td>{p['pending']}</td><td>{p['rework']}</td>"
                    f"<td>{p['cancelled']}</td><td>{match}</td>"
                    f"<td>{esc(confusion)}<ul>{errors}</ul></td></tr>"
                )
            match_header = "Matches final box set" if detection else "Matches final"
            confusion_header = "Profile note" if detection else "Confusion list"
            return f"""
            <h3>{esc(title)}</h3>
            <table><tr><th>Labeler</th><th>Labeled</th><th>Pending</th>
            <th>Rework</th><th>Cancelled</th><th>{match_header}</th>
            <th>{confusion_header}</th></tr>{rows}</table>
            """

        send_back_note = (
            "Send work back from a task page. Automatic send-back by "
            "quality bar compares labelers with the final label, and "
            + DETECTION_FINAL_MATCH_NOTE
            + "."
            if detection
            else "Send work back from a task page, or set a quality bar on "
            "the batch page for automatic send-back of wrong work "
            "below the bar."
        )
        original_profiles = quality["per_labeler_original"]
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Counts from this batch, with denominators. No grade, ranking, or
        pay decision is computed.</p>
        {profile_html("Original answers (before rework)", original_profiles)}
        {profile_html("Current answers (after rework)", quality["per_labeler"])}
        <p>{esc(send_back_note)}</p>
        <p><a href="/batch/{batch_id}/quality.csv">Download per-labeler
        quality profiles (CSV)</a> · <a
        href="/batch/{batch_id}/quality/print">Printable per-labeler
        quality sheet</a>: the same profiles on one clean page to
        print or file.</p>
        """
        return self.page(f"Quality — {batch['name']}", body, message, error)

    def quality_print_page(self, batch_id: int) -> bytes | None:
        """The per-labeler quality profiles as a clean printed
        sheet: the same report as the screen and CSV, no form or
        navigation. No grade, ranking, or pay decision."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        detection = batch["task_type"] == "detection"

        def profile_html(title: str, profiles: list[LabelerProfileRow]) -> str:
            rows = ""
            for prof in profiles:
                if detection:
                    confusion = (
                        f"{DETECTION_FINAL_MATCH_NOTE}; "
                        f"Final box sets decided: "
                        f"{quality['final_box_sets_decided']}"
                    )
                    match = confusion
                else:
                    confusion = (
                        "; ".join(
                            f"chose {c['chose']} x{c['count']} when "
                            f"final was {c['final']}"
                            for c in prof["confusion"]
                        )
                        or "no errors against final labels"
                    )
                    match = (
                        rate(prof["matched_final"], prof["compared_with_final"])
                        if prof["compared_with_final"]
                        else "no final labels to compare against yet"
                    )
                errors = "".join(
                    f"<li>Task {esc(e['external_id'])}: "
                    f"chose {esc(e['chose'])}, final {esc(e['final'])} "
                    f"({esc(e['provenance'])})</li>"
                    for e in prof["errors"]
                )
                rows += (
                    f"<tr><td>{esc(prof['name'])}</td>"
                    f"<td>{prof['submitted']}</td><td>{prof['pending']}</td>"
                    f"<td>{prof['rework']}</td><td>{prof['cancelled']}</td>"
                    f"<td>{esc(match)}</td>"
                    f"<td>{esc(confusion)}<ul>{errors}</ul></td></tr>"
                )
            if not rows:
                rows = '<tr><td colspan="7">No labeler profiles yet.</td></tr>'
            match_header = "Matches final box set" if detection else "Matches final"
            confusion_header = "Profile note" if detection else "Confusion list"
            return f"""
            <h2>{esc(title)}</h2>
            <table><tr><th>Labeler</th><th>Labeled</th><th>Pending</th>
            <th>Rework</th><th>Cancelled</th><th>{match_header}</th>
            <th>{confusion_header}</th></tr>{rows}</table>
            """

        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Per-labeler quality: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/quality">
Back to Per-labeler quality</a>
<a href="/batch/{batch_id}/quality.csv">
Download these profiles as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable per-labeler quality</h1>
<p>Batch {esc(batch["name"])}.{archived} Counts from this batch,
with denominators, before and after rework. Cancelled work stays
separate from error counts. No grade, ranking, or pay decision is
computed.</p>
{profile_html("Original answers (before rework)", quality["per_labeler_original"])}
{profile_html("Current answers (after rework)", quality["per_labeler"])}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
