"""Box agreement and IoU review screens for a detection batch."""

from ..store_common import (
    StoreError,
)
from .batches_quality_common import (
    BatchesQualityBaseMixin,
)
from .common import esc
from .print_style import PRINT_CLOSE, PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityDetectionPagesMixin(BatchesQualityBaseMixin):
    def boxes_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        form = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Two boxes count as the same box when their IoU (intersection
        over union) is at least a threshold <strong>you</strong> choose;
        there is no default and no sourced value. Matching is one-to-one
        within the same label, optimal (max total IoU) up to 12 boxes a
        side, greedy by descending IoU above that, and the method is
        named in the result. Beside the mean IoU, the median IoU is the
        middle matched-pair IoU (the mean of the two middle values for
        an even pair count; NIST/SEMATECH e-Handbook of Statistical
        Methods, 1.3.5.1 Measures of Location), undefined with no
        matched pair. Beside IoU, each matched pair shows its Dice
        coefficient (Dice 1945): twice the intersection area over the
        sum of the two box areas, with the mean over matched pairs; no
        good/bad band is invented for either value.</p>
        <form method="get" action="/batch/{batch_id}/boxes">
        <label>IoU threshold (above 0, at most 1)
        <input name="iou" value="{esc(threshold_text or "")}"></label>
        <button type="submit">Compare boxes</button></form>
        """
        if threshold_text is None or not threshold_text.strip():
            return self.page(f"Box agreement — {batch['name']}", form, message, error)
        try:
            threshold = float(threshold_text)
            report = self.store.box_agreement(batch_id, threshold)
        except (ValueError, StoreError) as exc:
            return self.page(
                f"Box agreement — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        mean = (
            f"{report['mean_iou']:.4f}"
            if report["mean_iou"] is not None
            else "not measurable (no matched boxes)"
        )
        median = (
            f"{report['median_iou']:.4f}"
            if report["median_iou"] is not None
            else "not measurable (no matched boxes)"
        )
        mean_dice = (
            f"{report['mean_dice']:.4f}"
            if report["mean_dice"] is not None
            else "not measurable (no matched boxes)"
        )
        rows = ""
        for row in report["rows"]:
            match = row["match"]
            pairs = (
                "; ".join(
                    f"{p['label']} IoU {p['iou']:.4f} Dice {p['dice']:.4f}"
                    for p in match["matched"]
                )
                or "none"
            )
            missing = (
                "; ".join(f"{a['label']} {a.get('bbox')}" for a in match["missing"])
                or "none"
            )
            extra = (
                "; ".join(f"{a['label']} {a.get('bbox')}" for a in match["extra"])
                or "none"
            )
            problems = "; ".join(match["problems"]) or "none"
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['labeler_a'])} vs {esc(row['labeler_b'])}</td>"
                f"<td>{esc(pairs)}</td><td>{esc(missing)}</td>"
                f"<td>{esc(extra)}</td><td>{esc(match['method'])}</td>"
                f"<td>{esc(problems)}</td></tr>"
            )
        body = (
            form
            + f"""
        <p>Threshold you chose: {report["threshold"]:g}.
        Tasks compared: {report["tasks_compared"]}.
        Matched boxes: {report["matched"]}.
        Missing boxes: {report["missing"]}.
        Extra boxes: {report["extra"]}.
        Mean IoU of matched boxes: {mean}.
        Median IoU of matched boxes: {median}.
        Mean Dice of matched boxes: {mean_dice}.</p>
        <p><a href="/batch/{batch_id}/boxes.csv?iou={report["threshold"]:g}">
        Download CSV</a> ·
        <a href="/batch/{batch_id}/boxes/print?iou={report["threshold"]:g}">
        Printable box agreement</a> ·
        <a href="/batch/{batch_id}/iou-review?iou={report["threshold"]:g}">
        Review disagreements only</a></p>
        <table><tr><th>Task</th><th>Labelers</th><th>Matched (IoU, Dice)</th>
        <th>Missing</th><th>Extra</th><th>Method</th><th>Problems</th></tr>
        {rows}</table>
        """
        )
        return self.page(f"Box agreement — {batch['name']}", body, message, error)

    def boxes_print_page(self, batch_id: int, threshold: float) -> bytes | None:
        """Every box comparison as a clean printed sheet: the same
        report the screen and the CSV show, no form or navigation.
        The threshold stays the leader's choice; the route refuses
        without one, exactly like the CSV export."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.box_agreement(batch_id, threshold)
        mean = (
            f"{report['mean_iou']:.4f}"
            if report["mean_iou"] is not None
            else "not measurable (no matched boxes)"
        )
        median = (
            f"{report['median_iou']:.4f}"
            if report["median_iou"] is not None
            else "not measurable (no matched boxes)"
        )
        mean_dice = (
            f"{report['mean_dice']:.4f}"
            if report["mean_dice"] is not None
            else "not measurable (no matched boxes)"
        )
        rows = ""
        for row in report["rows"]:
            match = row["match"]
            pairs = (
                "; ".join(
                    f"{p['label']} IoU {p['iou']:.4f} Dice {p['dice']:.4f}"
                    for p in match["matched"]
                )
                or "none"
            )
            missing = (
                "; ".join(f"{a['label']} {a.get('bbox')}" for a in match["missing"])
                or "none"
            )
            extra = (
                "; ".join(f"{a['label']} {a.get('bbox')}" for a in match["extra"])
                or "none"
            )
            problems = "; ".join(match["problems"]) or "none"
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['labeler_a'])} vs {esc(row['labeler_b'])}</td>"
                f"<td>{esc(pairs)}</td><td>{esc(missing)}</td>"
                f"<td>{esc(extra)}</td><td>{esc(match['method'])}</td>"
                f"<td>{esc(problems)}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="7">No double-labeled task compared yet.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Box agreement — {esc(batch["name"])}""", max_width="64rem")
            + """<p class="no-print">"""
            + f"""<a href="/batch/{batch_id}/boxes?iou={report["threshold"]:g}">
Back to box agreement</a>
<a href="/batch/{batch_id}/boxes.csv?iou={report["threshold"]:g}">
Download CSV</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Printable box agreement</h1>
<p>Batch {esc(batch["name"])}.{archived} Two boxes count as the
same box when their IoU (intersection over union) is at least the
threshold you chose; there is no default and no sourced value.
Matching is one-to-one within the same label, and the method is
named in each row. Beside the mean IoU, the median IoU is the middle
matched-pair IoU (the mean of the two middle values for an even pair
count; NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location), undefined with no matched pair. Beside IoU,
each matched pair shows its Dice coefficient (Dice 1945), twice the
intersection area over the sum of the two box areas; no good/bad band
is invented.</p>
<p>Threshold you chose: {report["threshold"]:g}.
Tasks compared: {report["tasks_compared"]}.
Matched boxes: {report["matched"]}.
Missing boxes: {report["missing"]}.
Extra boxes: {report["extra"]}.
Mean IoU of matched boxes: {mean}.
Median IoU of matched boxes: {median}.
        Mean Dice of matched boxes: {mean_dice}.</p>
<table><tr><th>Task</th><th>Labelers</th><th>Matched (IoU, Dice)</th>
<th>Missing</th><th>Extra</th><th>Method</th><th>Problems</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def iou_review_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        form = f"""
        <p><a href="/batch/{batch_id}/boxes">Back to box agreement</a></p>
        <p>Only comparisons whose box sets disagree at a threshold
        <strong>you</strong> choose are listed, worst first by
        disagreement share (missing + extra) / (matched + missing +
        extra); clean comparisons are counted beside the queue.
        There is no default threshold and no sourced value.</p>
        <form method="get" action="/batch/{batch_id}/iou-review">
        <label>IoU threshold (above 0, at most 1)
        <input name="iou" value="{esc(threshold_text or "")}"></label>
        <button type="submit">List disagreements</button></form>
        """
        if threshold_text is None or not threshold_text.strip():
            return self.page(
                f"IoU disagreement review — {batch['name']}", form, message, error
            )
        try:
            report = self.store.iou_review(batch_id, float(threshold_text))
        except (ValueError, StoreError) as exc:
            return self.page(
                f"IoU disagreement review — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        share = (
            f"{report['review_share'] * 100:.1f}%"
            if report["review_share"] is not None
            else "undefined (nothing compared)"
        )
        median_share = (
            f"{report['median_share'] * 100:.1f}%"
            if report["median_share"] is not None
            else "undefined (no listed share)"
        )
        rows = ""
        for row in report["rows"]:
            row_share = (
                f"{row['share'] * 100:.1f}%"
                if row["share"] is not None
                else "undefined"
            )
            mean = (
                f"{row['mean_iou']:.4f}"
                if row["mean_iou"] is not None
                else "not measurable"
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['labeler_a'])} vs {esc(row['labeler_b'])}</td>"
                f"<td>{row_share}</td><td>{row['matched']}</td>"
                f"<td>{esc('; '.join(row['missing_labels']) or 'none')}</td>"
                f"<td>{esc('; '.join(row['extra_labels']) or 'none')}</td>"
                f"<td>{mean}</td>"
                f"<td>{esc('; '.join(row['problems']) or 'none')}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="8">No disagreements at this threshold.</td></tr>'
        body = (
            form
            + f"""
        <p>Threshold you chose: {report["threshold"]:g}.
        Tasks compared: {report["tasks_compared"]}.
        Needing review: {report["needing_review"]} ({share}).
        Median disagreement share: {median_share}.
        Clean: {report["clean"]}.
        Matched boxes: {report["matched"]}.
        Missing boxes: {report["missing"]}.
        Extra boxes: {report["extra"]}.
        Problems: {report["problems"]}.</p>
        <p><a href="/batch/{batch_id}/iou-review.csv?iou={report["threshold"]:g}">
        Download CSV</a> ·
        <a href="/batch/{batch_id}/iou-review/print?iou={report["threshold"]:g}">
        Printable review</a></p>
        <table><tr><th>Task</th><th>Labelers</th><th>Disagreement</th>
        <th>Matched</th><th>Missing</th><th>Extra</th><th>Mean IoU</th>
        <th>Problems</th></tr>{rows}</table>
        """
        )
        return self.page(
            f"IoU disagreement review — {batch['name']}", body, message, error
        )

    def iou_review_print_page(self, batch_id: int, threshold: float) -> bytes | None:
        """The review queue as a clean printed page: the same report
        the screen and the CSV show, no form or editing controls.
        The threshold stays the leader's choice; the route refuses
        without one, exactly like the CSV export."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.iou_review(batch_id, threshold)
        share = (
            f"{report['review_share'] * 100:.1f}%"
            if report["review_share"] is not None
            else "undefined (nothing compared)"
        )
        median_share = (
            f"{report['median_share'] * 100:.1f}%"
            if report["median_share"] is not None
            else "undefined (no listed share)"
        )
        rows = ""
        for row in report["rows"]:
            row_share = (
                f"{row['share'] * 100:.1f}%"
                if row["share"] is not None
                else "undefined"
            )
            mean = (
                f"{row['mean_iou']:.4f}"
                if row["mean_iou"] is not None
                else "not measurable"
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['labeler_a'])} vs {esc(row['labeler_b'])}</td>"
                f"<td>{row_share}</td><td>{row['matched']}</td>"
                f"<td>{esc('; '.join(row['missing_labels']) or 'none')}</td>"
                f"<td>{esc('; '.join(row['extra_labels']) or 'none')}</td>"
                f"<td>{mean}</td>"
                f"<td>{esc('; '.join(row['problems']) or 'none')}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="8">No disagreements at this threshold.</td></tr>'
        body = (
            print_head(
                f"""IoU disagreement review — {esc(batch["name"])}""",
                max_width="64rem",
                sign=False,
            )
            + """<p class="no-print">"""
            + f"""<a href="/batch/{batch_id}/iou-review?iou={report["threshold"]:g}">
Back to the review screen</a>
<a href="/batch/{batch_id}/iou-review.csv?iou={report["threshold"]:g}">
Download CSV</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>IoU disagreement review — {esc(batch["name"])}</h1>
<p>Threshold you chose: {report["threshold"]:g}.
Tasks compared: {report["tasks_compared"]}.
Needing review: {report["needing_review"]} ({share}).
Median disagreement share: {median_share}.
Clean: {report["clean"]}.
Matched boxes: {report["matched"]}.
Missing boxes: {report["missing"]}.
Extra boxes: {report["extra"]}.
Problems: {report["problems"]}.</p>
<table><tr><th>Task</th><th>Labelers</th><th>Disagreement</th>
<th>Matched</th><th>Missing</th><th>Extra</th><th>Mean IoU</th>
<th>Problems</th></tr>{rows}</table>
"""
            + PRINT_CLOSE
        )
        return body.encode()
