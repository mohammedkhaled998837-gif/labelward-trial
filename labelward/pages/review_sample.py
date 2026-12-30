"""Random review sample screen: draw, review, error rate."""

import csv
import io
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_review_sample import ReviewSampleDetailRow, ReviewSampleRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head, print_sign_footer


class ReviewSampleStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def review_population(self, batch_id: int) -> int: ...

    def list_review_samples(self, batch_id: int) -> list[ReviewSampleRow]: ...

    def get_review_sample(self, sample_id: int) -> ReviewSampleDetailRow | None: ...


class ReviewSamplePagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> ReviewSampleStore: ...

    @staticmethod
    def _median_error_rate(
        samples: list[ReviewSampleDetailRow],
    ) -> Fraction | None:
        """Median error rate across active reviewed samples.

        Each active sample with at least one reviewed task weighs
        equally, whatever its size: its exact errors / reviewed
        fraction enters the median (the middle value after sorting,
        the mean of the two middle values for an even count, after
        the NIST/SEMATECH e-Handbook of Statistical Methods,
        1.3.5.1 Measures of Location). Unreviewed and cancelled
        samples stay outside; with none left the median is
        undefined, never zero. No error-rate target is invented.
        """
        rates = sorted(
            Fraction(sample["errors"], sample["reviewed"])
            for sample in samples
            if sample["status"] == "active" and sample["reviewed"] > 0
        )
        if not rates:
            return None
        middle = len(rates) // 2
        if len(rates) % 2:
            return rates[middle]
        return (rates[middle - 1] + rates[middle]) / 2

    @classmethod
    def _median_error_text(cls, samples: list[ReviewSampleDetailRow]) -> str:
        median = cls._median_error_rate(samples)
        value = "undefined" if median is None else f"{float(median):.4f}"
        return (
            "Median error rate across active reviewed samples: "
            f"{value}. Each active sample with a reviewed task "
            "weighs equally, whatever its size; the median is the "
            "middle exact errors / reviewed rate after sorting "
            "(the mean of the two middle rates for an even count; "
            "NIST/SEMATECH e-Handbook of Statistical Methods, "
            "1.3.5.1 Measures of Location). Unreviewed and "
            "cancelled samples stay outside, and with no active "
            "reviewed sample the median is undefined, never zero."
        )

    @staticmethod
    def _median_reviewed_tasks(
        samples: list[ReviewSampleDetailRow],
    ) -> Fraction | None:
        """Median reviewed tasks per active reviewed sample: the
        middle reviewed count over the same samples the median
        error rate reads (mean of the two middle counts for an
        even count; NIST/SEMATECH e-Handbook, 1.3.5.1).
        Unreviewed and cancelled samples stay outside; with none
        left undefined, never zero. No typical count invented."""
        counts = sorted(
            sample["reviewed"]
            for sample in samples
            if sample["status"] == "active" and sample["reviewed"] > 0
        )
        if not counts:
            return None
        middle = len(counts) // 2
        if len(counts) % 2:
            return Fraction(counts[middle])
        return Fraction(counts[middle - 1] + counts[middle], 2)

    @classmethod
    def _median_reviewed_text(cls, samples: list[ReviewSampleDetailRow]) -> str:
        median = cls._median_reviewed_tasks(samples)
        value = "undefined" if median is None else f"{float(median):.2f}"
        return (
            "Median reviewed tasks per active reviewed sample: "
            f"{value}. Each active sample with a reviewed task "
            "weighs equally; the median is the middle reviewed "
            "count after sorting (the mean of the two middle "
            "counts for an even count; NIST/SEMATECH e-Handbook "
            "of Statistical Methods, 1.3.5.1 Measures of "
            "Location). Unreviewed and cancelled samples stay "
            "outside, and with no active reviewed sample the "
            "median is undefined, never zero."
        )

    @staticmethod
    def _sample_rate_text(sample: ReviewSampleDetailRow) -> str:
        reviewed, errors = sample["reviewed"], sample["errors"]
        if sample["error_rate"] is None:
            return (
                f"{reviewed} of {sample['size']} reviewed; "
                "no error rate yet — review sampled tasks first, "
                "an unreviewed sample is not 0% error."
            )
        if sample["census"]:
            return (
                f"{reviewed} of {sample['size']} reviewed; errors "
                f"{errors}/{reviewed} = {sample['error_rate']:.4f}. "
                "Every task in the population was reviewed, so this "
                "is a census: the rate is exact, no interval."
            )
        return (
            f"{reviewed} of {sample['size']} reviewed; errors "
            f"{errors}/{reviewed} = {sample['error_rate']:.4f}; "
            f"Wilson score interval at {sample['confidence']}% "
            f"confidence: [{sample['interval_low']:.4f}, "
            f"{sample['interval_high']:.4f}]."
        )

    def _sample_summary_html(self, batch_id: int, sample: ReviewSampleDetailRow) -> str:
        rate_html = self._sample_rate_text(sample)
        status = sample["status"]
        if status == "cancelled":
            status += f" by {sample['cancelled_by']}: {sample['cancel_reason']}"
        return f"""
        <h2>Sample {sample["id"]} ({esc(status)})</h2>
        <p>Size {sample["size"]} of population {sample["population"]}
        tasks with a final; seed {sample["seed"]}; confidence
        {sample["confidence"]}%; drawn by {esc(sample["drawn_by"])}
        at {esc(sample["drawn_at"])}.
        <a href="/batch/{batch_id}/review-sample/{sample["id"]}.csv">
        Export CSV</a>
        <a href="/batch/{batch_id}/review-sample/{sample["id"]}/print">
        Printable audit sheet</a></p>
        <p>{esc(rate_html)}</p>
        """

    def _sample_items_html(self, batch_id: int, sample: ReviewSampleDetailRow) -> str:
        rows = ""
        for item in sample["items"]:
            content = (item["text"] or item["image"] or "")[:90]
            verdict = item["verdict"] or "not reviewed"
            who = f" by {item['reviewer']}" if item["reviewer"] else ""
            note = f" — {item['note']}" if item["note"] else ""
            actions = ""
            if sample["status"] == "active":
                actions = self.form(
                    f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
                    f'<input type="hidden" name="item_id" '
                    f'value="{item["item_id"]}">'
                    '<label><input type="radio" name="verdict" '
                    'value="correct"> correct</label> '
                    '<label><input type="radio" name="verdict" '
                    'value="error"> error</label> '
                    '<label>Reviewed by <input name="reviewer" required>'
                    '</label> <label>Note <input name="note"></label>',
                    "Record verdict",
                )
                if item["verdict"]:
                    actions += self.form(
                        f"/batch/{batch_id}/review-sample/{sample['id']}/verdict/clear",
                        f'<input type="hidden" name="item_id" '
                        f'value="{item["item_id"]}">'
                        '<label>Cleared by <input name="actor" required>'
                        "</label>",
                        "Clear verdict",
                    )
            rows += (
                f'<tr><td><a href="/item/{item["item_id"]}">'
                f"{esc(item['external_id'])}</a></td>"
                f'<td dir="auto">{esc(content)}</td>'
                f"<td>{esc(item['final_text'])}</td>"
                f"<td>{esc(verdict + who + note)}</td>"
                f"<td>{actions}</td></tr>"
            )
        return f"""
        <table><tr><th>Task</th><th>Content</th><th>Final</th>
        <th>Verdict</th><th>Review</th></tr>{rows}</table>
        """

    def _sample_status_form_html(
        self, batch_id: int, sample: ReviewSampleDetailRow
    ) -> str:
        if sample["status"] == "active":
            return self.form(
                f"/batch/{batch_id}/review-sample/{sample['id']}/cancel",
                '<label>Cancelled by <input name="actor" required></label> '
                '<label>Reason <input name="reason" required></label>',
                "Cancel this sample",
            )
        return self.form(
            f"/batch/{batch_id}/review-sample/{sample['id']}/restore",
            '<label>Restored by <input name="actor" required></label>',
            "Restore this sample",
        )

    def review_sample_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        population = self.store.review_population(batch_id)
        draw_form = self.form(
            f"/batch/{batch_id}/review-sample",
            f"<p>Population: {population} tasks with a final "
            "(excluded and unfinished tasks are not sampled). "
            "Choose the size, the seed (start number), and the "
            "confidence level yourself — the program chooses none "
            "of them.</p>"
            '<label>Sample size <input name="size" type="number" '
            'min="1" required></label> '
            '<label>Seed (start number) <input name="seed" '
            'type="number" min="0" required></label> '
            "Confidence: "
            '<label><input type="radio" name="confidence" value="90">'
            " 90%</label> "
            '<label><input type="radio" name="confidence" value="95">'
            " 95%</label> "
            '<label><input type="radio" name="confidence" value="99">'
            " 99%</label> "
            '<label>Drawn by <input name="drawn_by" required></label>',
            "Draw review sample",
        )
        samples = self._sample_details(batch_id)
        sections = ""
        for sample in reversed(samples):
            sections += (
                self._sample_summary_html(batch_id, sample)
                + self._sample_items_html(batch_id, sample)
                + self._sample_status_form_html(batch_id, sample)
            )
        if not sections:
            sections = "<p>No review sample drawn yet for this batch.</p>"
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a>
        <a href="/batch/{batch_id}/review-sample/print">
        Printable review samples</a>
        <a href="/batch/{batch_id}/review-sample.csv">
        Download review samples as CSV</a>
        <a href="/batch/{batch_id}/sample-cancellations/print">
        Printable sample cancellations and restorations</a>
        <a href="/batch/{batch_id}/sample-cancellations.csv">
        Download sample cancellations and restorations as CSV</a>
        <a href="/batch/{batch_id}/sample-draws/print">
        Printable sample draws</a>
        <a href="/batch/{batch_id}/sample-draws.csv">
        Download sample draws as CSV</a>
        <a href="/sample-decisions/print">
        Printable review-sample decisions across batches</a>
        <a href="/sample-decisions.csv">
        Review-sample decisions across batches (CSV)</a>
        <a href="/batch/{batch_id}/cleared-verdicts/print">
        Printable cleared review verdicts</a>
        <a href="/batch/{batch_id}/cleared-verdicts.csv">
        Cleared verdicts as CSV</a>
        <a href="/batch/{batch_id}/review-verdicts/print">
        Printable review verdicts</a>
        <a href="/batch/{batch_id}/review-verdicts.csv">
        Review verdicts as CSV</a></p>
        <h2>Draw a random review sample</h2>
        {draw_form}
        <p class="muted">How the draw works, so anyone can reproduce
        it: every task with a final is ranked by SHA-256 of
        "seed:batch:task id" and the first ones up to your size are
        taken. Same seed, same size, same population = same tasks.
        The error rate is errors / reviewed, with a Wilson score
        interval (Wilson 1927,
        https://doi.org/10.1080/01621459.1927.10502953) at the
        confidence level you declared. The interval treats the
        reviewed tasks as a binomial sample; no finite-population
        correction is applied, so on a small batch it reads wider
        than the batch alone would need. What counts as an error
        is your judgment, recorded per task with your name.</p>
        <p>{esc(self._median_error_text(samples))}</p>
        <p>{esc(self._median_reviewed_text(samples))}</p>
        {sections}
        """
        return self.page(f"Review sample — {batch['name']}", body, message, error)

    def review_sample_print_page(self, batch_id: int, sample_id: int) -> bytes | None:
        """One sample as a clean printed audit sheet: the declared
        size, seed, and confidence, the same reviewed/error counts,
        rate, and interval the screen and CSV show, and one row per
        sampled task. No editing controls or navigation. A cancelled
        sample prints as cancelled with its reason, so the paper
        record cannot be read as a live audit."""
        batch = self.store.get_batch(batch_id)
        sample = self.store.get_review_sample(sample_id)
        if not batch or sample is None or sample["batch_id"] != batch_id:
            return None
        status = sample["status"]
        if status == "cancelled":
            status += f" by {sample['cancelled_by']}: {sample['cancel_reason']}"
        rows = "".join(
            f"<tr><td>{esc(item['external_id'])}</td>"
            f'<td dir="auto">{esc(item["text"] or item["image"] or "")}</td>'
            f"<td>{esc(item['final_text'])}</td>"
            f"<td>{esc(item['verdict'] or 'not reviewed')}</td>"
            f"<td>{esc(item['reviewer'] or '')}</td>"
            f"<td>{esc(item['note'] or '')}</td>"
            f"<td>{esc(item['reviewed_at'] or '')}</td></tr>"
            for item in sample["items"]
        )
        if not rows:
            rows = '<tr><td colspan="7">No sampled tasks.</td></tr>'
        declared = (
            f"Size {sample['size']} of population "
            f"{sample['population']} tasks with a final; "
            f"seed {sample['seed']}; "
            f"confidence {sample['confidence']}%; drawn by "
            f"{esc(sample['drawn_by'])} at {esc(sample['drawn_at'])}."
        )
        body = (
            print_head(
                f"Review sample {sample_id} — {esc(batch['name'])}",
                "62rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/review-sample">Back to
the review sample screen</a>
<a href="/batch/{batch_id}/review-sample/{sample_id}.csv">Export CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Review sample {sample_id} — {esc(batch["name"])}</h1>
<p>Status: {esc(status)}. {declared}</p>
<p>{esc(self._sample_rate_text(sample))}</p>
<p>How the draw works, so anyone can reproduce it: every task with
a final is ranked by SHA-256 of "seed:batch:task id" and the first
ones up to the declared size are taken. The error rate is errors /
reviewed, with a Wilson score interval (Wilson 1927,
https://doi.org/10.1080/01621459.1927.10502953) at the declared
confidence level. The interval treats the reviewed tasks as a
binomial sample; no finite-population correction is applied. What
counts as an error is the reviewer's judgment, recorded per task.</p>
<table><tr><th>Task</th><th>Content</th><th>Final</th><th>Verdict</th>
<th>Reviewer</th><th>Note</th><th>Reviewed at</th></tr>{rows}</table>
"""
            + print_sign_footer("Reviewed by / date", "Accepted by / date")
        )
        return body.encode()

    def _sample_details(self, batch_id: int) -> list[ReviewSampleDetailRow]:
        details = []
        for summary in self.store.list_review_samples(batch_id):
            sample = self.store.get_review_sample(summary["id"])
            if sample is not None:
                details.append(sample)
        return details

    def review_samples_print_page(self, batch_id: int) -> bytes | None:
        """Every sample drawn for one batch as a clean printed list:
        the same declared size, seed, and confidence, reviewed and
        error counts, rate, and interval the screen shows per
        sample. Totals count active samples only; a cancelled
        sample stays named with its reason, outside the totals, so
        the paper record cannot be read as a live audit. No
        editing controls or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        samples = self._sample_details(batch_id)
        active = [s for s in samples if s["status"] == "active"]
        cancelled = len(samples) - len(active)
        reviewed = sum(s["reviewed"] for s in active)
        errors = sum(s["errors"] for s in active)
        rows = ""
        for sample in samples:
            status = sample["status"]
            if status == "cancelled":
                status += f" by {sample['cancelled_by']}: {sample['cancel_reason']}"
            rows += (
                f"<tr><td>{sample['id']}</td>"
                f"<td>{esc(status)}</td>"
                f"<td>{sample['size']}</td>"
                f"<td>{sample['population']}</td>"
                f"<td>{sample['seed']}</td>"
                f"<td>{sample['confidence']}%</td>"
                f"<td>{esc(sample['drawn_by'])}</td>"
                f"<td>{esc(sample['drawn_at'])}</td>"
                f"<td>{esc(self._sample_rate_text(sample))}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="9">No review sample drawn yet '
                "for this batch.</td></tr>"
            )
        body = (
            print_head(
                f"Printable review samples — {esc(batch['name'])}",
                "62rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/review-sample">Back to
the review sample screen</a>
<a href="/batch/{batch_id}/review-sample.csv">Export CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable review samples — {esc(batch["name"])}</h1>
<p>Samples {len(samples)} · Active {len(active)} ·
Cancelled {cancelled} · Reviewed on active samples {reviewed} ·
Errors on active samples {errors}. Totals count active samples
only; a cancelled sample stays named with its reason, outside the
totals. {esc(self._median_error_text(samples))}
{esc(self._median_reviewed_text(samples))}
The error rate is errors / reviewed with a Wilson score
interval (Wilson 1927,
https://doi.org/10.1080/01621459.1927.10502953) at the confidence
level declared on each sample; an unreviewed sample has no error
rate yet, never 0%.</p>
<table><tr><th>Sample</th><th>Status</th><th>Size</th>
<th>Population</th><th>Seed</th><th>Confidence</th><th>Drawn by</th>
<th>Drawn at</th><th>Reviewed and error rate</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def review_samples_csv(self, batch_id: int) -> str | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "sample_id",
                "status",
                "size",
                "seed",
                "confidence_percent",
                "population_finals",
                "reviewed",
                "errors",
                "error_rate",
                "wilson_low",
                "wilson_high",
                "census",
                "drawn_by",
                "drawn_at",
                "cancelled_by",
                "cancel_reason",
                "median_error_rate",
                "median_reviewed_tasks",
            ]
        )
        samples = self._sample_details(batch_id)
        median = self._median_error_rate(samples)
        median_reviewed = self._median_reviewed_tasks(samples)
        for sample in samples:
            writer.writerow(
                [
                    _csv_cell(batch["name"]),
                    sample["id"],
                    sample["status"],
                    sample["size"],
                    sample["seed"],
                    sample["confidence"],
                    sample["population"],
                    sample["reviewed"],
                    sample["errors"],
                    ""
                    if sample["error_rate"] is None
                    else f"{sample['error_rate']:.4f}",
                    ""
                    if sample["interval_low"] is None
                    else f"{sample['interval_low']:.4f}",
                    ""
                    if sample["interval_high"] is None
                    else f"{sample['interval_high']:.4f}",
                    "yes" if sample["census"] else "no",
                    _csv_cell(sample["drawn_by"]),
                    _csv_cell(sample["drawn_at"]),
                    _csv_cell(sample["cancelled_by"] or ""),
                    _csv_cell(sample["cancel_reason"] or ""),
                    "" if median is None else f"{float(median):.4f}",
                    "" if median_reviewed is None else f"{float(median_reviewed):.2f}",
                ]
            )
        return out.getvalue()
