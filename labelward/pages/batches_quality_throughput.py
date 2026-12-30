"""Labeler throughput and lead-time outlier screens for a batch."""

from ..store_common import (
    StoreError,
)
from .batches_quality_common import (
    BatchesQualityBaseMixin,
    _batches_quality_rate_text,
)
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityThroughputPagesMixin(BatchesQualityBaseMixin):
    def throughput_page(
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
        <p>How fast each labeler's current answers were recorded,
        from the <code>lead_time</code> seconds the import carried.
        Tasks per hour is timed answers x 3600 / total recorded
        seconds, beside the mean, median, Tukey trimean
        ((Q1 + 2*median + Q3) / 4; Tukey 1977), median absolute
        deviation (the unscaled median of |recorded - median|;
        Hampel 1974), first and third quartiles, interquartile range
        (Q3 - Q1; inclusive linear interpolation, Hyndman and Fan
        1996 type 7), and fastest, slowest, and range (slowest -
        fastest; NIST/SEMATECH e-Handbook 1.3.5.6) of recorded
        time. Answers with no recorded time are counted beside,
        never guessed; no recorded times, or a zero total, is
        <strong>undefined</strong>, never 0 or infinite. Excluded
        and gold tasks never enter.</p>
        """
        try:
            report = self.store.labeler_throughput(batch_id)
        except StoreError as exc:
            return self.page(
                f"Labeler throughput — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        rows = "".join(
            f"<tr><td>{esc(row['labeler_name'])}</td>"
            f"<td>{row['answered']}</td><td>{row['timed']}</td>"
            f"<td>{row['untimed']}</td>"
            f"<td>{row['total_seconds']:.4f}</td>"
            f"<td>{_batches_quality_rate_text(row['mean_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['median_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['trimean_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['median_absolute_deviation_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['first_quartile_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['third_quartile_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['interquartile_range_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['fastest_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['slowest_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['range_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['tasks_per_hour'])}</td></tr>"
            for row in report["labelers"]
        )
        if not rows:
            rows = '<tr><td colspan="15">No labeler is assigned yet.</td></tr>'
        body = (
            intro + f'<p><a href="/batch/{batch_id}/throughput.csv">'
            "Download CSV</a> (one row per labeler), or open the "
            f'<a href="/batch/{batch_id}/throughput/print">'
            "Printable labeler throughput sheet</a>.</p>"
            "<table><tr><th>Labeler</th><th>Answered</th>"
            "<th>Timed</th><th>No recorded time</th>"
            "<th>Total seconds</th><th>Mean seconds</th>"
            "<th>Median seconds</th><th>Trimean seconds</th>"
            "<th>Median absolute deviation seconds</th>"
            "<th>First quartile seconds</th>"
            "<th>Third quartile seconds</th>"
            "<th>Interquartile range seconds</th>"
            "<th>Fastest seconds</th><th>Slowest seconds</th>"
            "<th>Range seconds</th>"
            "<th>Tasks per hour</th></tr>"
            f"{rows}</table>"
        )
        return self.page(f"Labeler throughput — {batch['name']}", body, message, error)

    def throughput_print_page(self, batch_id: int) -> bytes | None:
        """The throughput report as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.labeler_throughput(batch_id)
        rows = "".join(
            f"<tr><td>{esc(row['labeler_name'])}</td>"
            f"<td>{row['answered']}</td><td>{row['timed']}</td>"
            f"<td>{row['untimed']}</td>"
            f"<td>{row['total_seconds']:.4f}</td>"
            f"<td>{_batches_quality_rate_text(row['mean_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['median_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['trimean_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['median_absolute_deviation_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['first_quartile_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['third_quartile_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['interquartile_range_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['fastest_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['slowest_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['range_seconds'])}</td>"
            f"<td>{_batches_quality_rate_text(row['tasks_per_hour'])}</td></tr>"
            for row in report["labelers"]
        )
        if not rows:
            rows = '<tr><td colspan="15">No labeler is assigned yet.</td></tr>'
        answered = sum(row["answered"] for row in report["labelers"])
        timed = sum(row["timed"] for row in report["labelers"])
        untimed = sum(row["untimed"] for row in report["labelers"])
        total = sum(row["total_seconds"] for row in report["labelers"])
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Labeler throughput: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/throughput">
Back to Labeler throughput</a>
<a href="/batch/{batch_id}/throughput.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeler throughput</h1>
<p>Batch {esc(batch["name"])}.{archived} answered {answered},
timed {timed}, no recorded time {untimed}, total recorded
{total:.4f} seconds. How fast each labeler's current answers were
recorded, from the <code>lead_time</code> seconds the import
carried. Tasks per hour is timed answers x 3600 / total recorded
seconds, beside the mean, median, Tukey trimean
((Q1 + 2*median + Q3) / 4; Tukey 1977), median absolute deviation
(the unscaled median of |recorded - median|; Hampel 1974), first and
third quartiles, interquartile range (Q3 - Q1; inclusive linear
interpolation, Hyndman and Fan 1996 type 7), and fastest, slowest,
and range (slowest - fastest; NIST/SEMATECH e-Handbook 1.3.5.6) of
recorded time. Answers with no
recorded time are counted beside, never guessed; no recorded
times, or a zero total, is <strong>undefined</strong>, never 0 or
infinite. Excluded and gold tasks never enter.</p>
<table><tr><th>Labeler</th><th>Answered</th><th>Timed</th>
<th>No recorded time</th><th>Total seconds</th><th>Mean seconds</th>
<th>Median seconds</th><th>Trimean seconds</th>
<th>Median absolute deviation seconds</th>
<th>First quartile seconds</th>
<th>Third quartile seconds</th><th>Interquartile range seconds</th>
<th>Fastest seconds</th><th>Slowest seconds</th><th>Range seconds</th>
<th>Tasks per hour</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def time_outliers_page(
        self,
        batch_id: int,
        factor_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        form = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Current answers whose recorded <code>lead_time</code> is
        far from this batch's median recorded time. You enter the
        factor: slow is strictly over factor x median, fast is
        strictly under median / factor, and exactly at either
        bound is not an outlier. There is no default factor and
        no sourced value. Answers with no recorded time are
        counted beside, never guessed; excluded and gold tasks
        never enter.</p>
        <form method="get" action="/batch/{batch_id}/time-outliers">
        <label>Outlier factor (above 1)
        <input name="factor" value="{esc(factor_text or "")}"></label>
        <button type="submit">List outliers</button></form>
        """
        if factor_text is None or not factor_text.strip():
            return self.page(
                f"Lead-time outliers — {batch['name']}", form, message, error
            )
        try:
            report = self.store.time_outliers(batch_id, factor_text)
        except StoreError as exc:
            return self.page(
                f"Lead-time outliers — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        median = report["median_seconds"]
        if median is None:
            summary = (
                f"<p>Answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. The median recorded time is "
                "<strong>undefined</strong> (no timed answers), so "
                "no outlier is listed.</p>"
            )
        elif median == 0:
            summary = (
                f"<p>Answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. The median is 0 seconds, so "
                "a ratio to it is not a number and no outlier is "
                "listed.</p>"
            )
        else:
            summary = (
                f"<p>Answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. Median recorded time "
                f"{median:.4f} seconds; at factor "
                f"{report['factor']:f}: slow {report['slow']}, "
                f"fast {report['fast']}.</p>"
            )
        rows = (
            "".join(
                f"<tr><td>{esc(row['direction'])}</td>"
                f'<td><a href="/item/{row["item_id"]}">'
                f"{esc(row['external_id'])}</a></td>"
                f"<td>{esc(row['labeler_name'])}</td>"
                f"<td>{row['seconds']:.4f}</td>"
                f"<td>{row['ratio']:.4f}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="5">No outlier at your factor.</td></tr>'
        )
        body = (
            form
            + summary
            + f"""
        <p><a href="/batch/{batch_id}/time-outliers.csv?factor={report["factor"]:f}">
        Download CSV</a> (factor and median on every row), or open the
        <a href="/batch/{batch_id}/time-outliers/print?factor={report["factor"]:f}">
        Printable lead-time outliers</a> sheet.</p>
        <table><tr><th>Direction</th><th>Task</th><th>Labeler</th>
        <th>Seconds</th><th>Ratio to median</th></tr>
        {rows}</table>
        """
        )
        return self.page(f"Lead-time outliers — {batch['name']}", body, message, error)

    def time_outliers_print_page(
        self, batch_id: int, factor_text: str | None = None
    ) -> bytes | None:
        """The outliers report as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation.
        Without the lead's factor the store refuses by name, like
        the CSV; there is no invented default."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.time_outliers(batch_id, factor_text)
        rows = (
            "".join(
                f"<tr><td>{esc(row['direction'])}</td>"
                f"<td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['labeler_name'])}</td>"
                f"<td>{row['seconds']:.4f}</td>"
                f"<td>{row['ratio']:.4f}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="5">No outlier at your factor.</td></tr>'
        )
        archived = archived_print_note(batch["archived_at"])
        median = report["median_seconds"]
        if median is None:
            summary = (
                f"answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. The median recorded time is "
                "<strong>undefined</strong> (no timed answers), so "
                "no outlier is listed."
            )
        elif median == 0:
            summary = (
                f"answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. The median is 0 seconds, so "
                "a ratio to it is not a number and no outlier is "
                "listed."
            )
        else:
            summary = (
                f"answered {report['answered']}, timed "
                f"{report['timed']}, no recorded time "
                f"{report['untimed']}. Median recorded time "
                f"{median:.4f} seconds; at factor "
                f"{report['factor']:f}: slow {report['slow']}, "
                f"fast {report['fast']}."
            )
        body = (
            print_head(f"""Lead-time outliers: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a
href="/batch/{batch_id}/time-outliers?factor={report["factor"]:f}">
Back to Lead-time outliers</a>
<a
href="/batch/{batch_id}/time-outliers.csv?factor={report["factor"]:f}">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable lead-time outliers</h1>
<p>Batch {esc(batch["name"])}.{archived} Current answers whose
recorded <code>lead_time</code> is far from this batch's median
recorded time, at the factor you entered: slow is strictly over
factor x median, fast is strictly under median / factor, and
exactly at either bound is not an outlier. There is no default
factor and no sourced value. Answers with no recorded time are
counted beside, never guessed; excluded and gold tasks never
enter.</p>
<p>{summary}</p>
<table><tr><th>Direction</th><th>Task</th><th>Labeler</th>
<th>Seconds</th><th>Ratio to median</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
