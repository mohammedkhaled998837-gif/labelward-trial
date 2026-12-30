"""Agreement and disagreement screens for a batch."""

from ..store_common import (
    DETECTION_AGREEMENT_NOTE,
)
from ..store_periods_month_types import AgreementSummaryRow
from ..store_quality_agreement import AgreementRow
from .batches_quality_common import (
    Batch,
    BatchesQualityBaseMixin,
    Quality,
)
from .common import esc, measure, rate
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityAgreementPagesMixin(BatchesQualityBaseMixin):
    def _span_html(
        self, agreement: AgreementRow | AgreementSummaryRow, anchor: bool = False
    ) -> str:
        spans = agreement.get("span_agreement")
        if spans is None or not spans["tasks_compared"]:
            return ""
        pair_rows = "".join(
            f"<tr><td>{esc(p['labeler_a'])}</td><td>{esc(p['labeler_b'])}</td>"
            f"<td>{p['spans_a']} vs {p['spans_b']}</td>"
            f"<td>exact {p['exact']}</td>"
            f"<td>partial {p['partial_pairs']} "
            f"(credit {p['partial_credit']:.4f})</td>"
            f"<td>unmatched {p['unmatched_a']} vs {p['unmatched_b']}</td>"
            f"<td>{measure(p['exact_rate'], 1)}</td>"
            f"<td>{measure(p['exact_jaccard'], 1)}</td>"
            f"<td>{measure(p['credited_rate'], 1)}</td></tr>"
            for p in spans["pairs"]
        )
        person_rows = "".join(
            f"<tr><td>{esc(p['name'])}</td><td>{p['spans']}</td>"
            f"<td>exact {p['exact']}</td>"
            f"<td>partial {p['partial_pairs']} "
            f"(credit {p['partial_credit']:.4f})</td>"
            f"<td>unmatched {p['unmatched']}</td>"
            f"<td>{measure(p['credited_share'], 1)}</td></tr>"
            for p in spans["per_labeler"]
        )
        anchor_id = ' id="span-agreement"' if anchor else ""
        return f"""
        <h4{anchor_id}>Text span agreement</h4>
        <p>Over {spans["tasks_compared"]} double-labeled task(s) with
        spans. Exact = same label and same offsets. Partial credit =
        overlap/union of the two ranges, matched one-to-one by largest
        overlap; there is no threshold to choose, and different-label
        spans never match. Exact Jaccard = exact/(spans A + spans B
        - exact), the plain overlap of the two exact-span sets
        (Jaccard index, scikit-learn jaccard_score). Credited rate =
        2*(exact + partial credit)/(spans A + spans B). Median
        credited rate = the middle pair credited rate (mean of the
        two middle rates for an even pair count; NIST/SEMATECH
        e-Handbook 1.3.5.1), each pair weighted equally:
        {measure(spans["median_credited_rate"], len(spans["pairs"]))}.</p>
        <table><tr><th>Labeler A</th><th>Labeler B</th><th>Spans</th>
        <th>Exact</th><th>Partial</th><th>Unmatched</th>
        <th>Exact rate</th><th>Exact Jaccard</th><th>Credited rate</th></tr>
        {pair_rows}</table>
        <table><tr><th>Labeler</th><th>Spans</th><th>Exact</th>
        <th>Partial</th><th>Unmatched</th><th>Credited share</th></tr>
        {person_rows}</table>
        """

    def _agreement_html(
        self,
        title: str,
        agreement: AgreementRow | AgreementSummaryRow,
        anchor: bool = False,
    ) -> str:
        if agreement.get("task_type") == "detection":
            return f"""
        <h3>{esc(title)}</h3>
        <p>Double-labeled tasks finished by both: {agreement["double_finished"]}.
        {esc(DETECTION_AGREEMENT_NOTE)}
        Exact box-set match (identical box sets only; not an agreement
        measure): {agreement["exact_box_set_matched"]}/{
                agreement["exact_box_set_compared"]
            }.
        Tasks whose box sets differ are listed below for adjudication.</p>
        {self._span_html(agreement, anchor)}
        """
        if agreement["raw_compared"]:
            raw = rate(agreement["raw_agreed"], agreement["raw_compared"])
        else:
            raw = (
                "no agreement measurable yet (0 double-labeled tasks finished by both)"
            )
        pair_rows = (
            "".join(
                f"<tr><td>{esc(p['labeler_a'])}</td><td>{esc(p['labeler_b'])}</td>"
                f"<td>{p['agreed']}/{p['compared']}</td>"
                f"<td>{measure(p['kappa'], p['compared'])}</td>"
                "<td>"
                + esc(
                    ", ".join(
                        f"{c['a']} vs {c['b']} x{c['count']}" for c in p["confusion"]
                    )
                )
                + "</td></tr>"
                for p in agreement["pairwise"]
            )
            or '<tr><td colspan="5">No pair of labelers shares '
            "a finished task.</td></tr>"
        )
        alpha = measure(agreement["alpha"], agreement["raw_compared"])
        return f"""
        <h3>{esc(title)}</h3>
        <p>Double-labeled tasks finished by both: {agreement["double_finished"]}.
        Raw agreement: {raw}.
        Krippendorff's alpha (nominal): {alpha}.</p>
        <table><tr><th>Labeler A</th><th>Labeler B</th><th>Agreed</th>
        <th>Cohen's kappa</th><th>Disagreement pairs (A vs B)</th></tr>
        {pair_rows}</table>
        {self._span_html(agreement, anchor)}
        """

    def _disagreement_rows(self, quality: Quality, batch: Batch, link: bool) -> str:
        rows = ""
        for state in quality["original"]["disagreements"]:
            answers = ", ".join(
                f"{s['labeler_name']}: "
                f"{s['original_label'] or self._boxes_text(s['original_annotations'])}"
                for s in state["all_submissions"]
            )
            adjudication = state["adjudication"]
            status = (
                "adjudicated: "
                + (
                    adjudication["final_label"]
                    or self._boxes_text(adjudication["final_annotations"])
                )
                + f" — {adjudication['reason']}"
                if adjudication
                else "not adjudicated yet"
            )
            item_text = (state["item"]["text"] or state["item"]["image"] or "")[:90]
            task = (
                f'<a href="/item/{state["item"]["id"]}">'
                f"{esc(state['item']['external_id'])}</a>"
                if link
                else esc(state["item"]["external_id"])
            )
            rows += (
                f"<tr><td>{task}</td>"
                f'<td dir="auto">{esc(item_text)}</td>'
                f"<td>{esc(answers)}</td><td>{esc(status)}</td></tr>"
            )
        if not rows:
            if batch["task_type"] == "detection":
                agreed_text = (
                    f"exact box-set match "
                    f"{quality['original']['exact_box_set_matched']}/"
                    f"{quality['original']['exact_box_set_compared']}"
                )
            else:
                agreed_text = (
                    f"{quality['original']['raw_agreed']}/"
                    f"{quality['original']['raw_compared']} agreed"
                )
            rows = (
                '<tr><td colspan="4">No disagreements in the original '
                f"answers ({agreed_text}).</td></tr>"
            )
        return rows

    def disagreements_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        rows = self._disagreement_rows(quality, batch, link=True)
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p><a href="/batch/{batch_id}/disagreements.csv">Download CSV</a>
        (one row per original disagreement, summary on every row).</p>
        {
            self._agreement_html(
                "Original answers (before rework)", quality["original"], anchor=True
            )
        }
        {self._agreement_html("Current answers (after rework)", quality)}
        <p><a href="/batch/{batch_id}/boxes">Box agreement (IoU)</a>:
        matched, missing, and extra boxes at a threshold you choose.</p>
        <p><a href="/batch/{batch_id}/iou-review">IoU disagreement
        review</a>: only the comparisons whose box sets disagree,
        worst first, at a threshold you choose.</p>
        <p><a href="/batch/{batch_id}/triage">Adjudication triage</a>:
        the current disagreements blocking delivery, in an order
        you choose.</p>
        <p><a href="/batch/{batch_id}/adjudication-aging">Disagreement
        aging</a>: how long each blocking disagreement has waited,
        oldest first, at an as-of date you enter.</p>
        <p><a href="/batch/{batch_id}/balance">Label balance</a>:
        the final label distribution against target shares you enter.</p>
        <p><a href="/batch/{batch_id}/assignment-fairness">Assignment
        fairness</a>: each labeler's share of this batch's standing
        assignments against target shares you enter.</p>
        <p><a href="/batch/{batch_id}/pairs">Labeler pair matrix</a>:
        every pair of labelers, including pairs that never shared a
        finished task.</p>
        <p><a href="/batch/{batch_id}/fleiss">Fleiss' kappa</a>:
        chance-corrected agreement across three or more labelers
        on the same tasks.</p>
        <p><a href="/batch/{batch_id}/label-agreement">Per-label
        agreement</a>: which label drives disagreement, pair by
        pair.</p>
        <p><a href="/batch/{batch_id}/drift">Label drift</a>:
        the final label distribution against another batch you choose.</p>
        <p><a href="/batch/{batch_id}/cost-per-task">Cost per final
        task</a>: the pay of wage statements you select, divided by
        this batch's final tasks.</p>
        <p><a href="/batch/{batch_id}/uncertainty">Prediction
        uncertainty queue</a>: the model's least-confident tasks,
        below a confidence threshold you enter.</p>
        <p><a href="/batch/{batch_id}/disagreements/print">Printable
        agreement sheet</a>: this page's original and current
        agreement and the disagreement list on one clean sheet for
        paper or PDF.</p>
        <h2>Disagreement list (original answers)</h2>
        <table><tr><th>Task</th><th>Content</th><th>Answers</th>
        <th>Adjudication</th></tr>{rows}</table>
        <p class="muted">Cohen's kappa: Cohen (1960),
        https://doi.org/10.1177/001316446002000104. Krippendorff's alpha
        (nominal): Krippendorff (2011),
        https://repository.upenn.edu/asc_papers/43. No pass/fail band is
        applied; that judgment is yours, with the counts in front of you.</p>
        """
        return self.page(f"Agreement — {batch['name']}", body, message, error)

    def disagreements_print_page(self, batch_id: int) -> bytes | None:
        """Agreement and the disagreement list as a clean printed
        sheet: the same store.quality report as the screen, no form
        or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        rows = self._disagreement_rows(quality, batch, link=False)
        count = len(quality["original"]["disagreements"])
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Agreement: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/disagreements">
Back to Agreement &amp; disagreements</a>
<a href="/batch/{batch_id}/disagreements.csv">
Download disagreements as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable agreement &amp; disagreements</h1>
<p>Batch {esc(batch["name"])}.{archived}
{count} disagreement(s) in the original answers. Raw agreement is
always the count and the rate together; Cohen's kappa
(Cohen 1960, https://doi.org/10.1177/001316446002000104) and
Krippendorff's alpha, nominal (Krippendorff 2011,
https://repository.upenn.edu/asc_papers/43), are undefined — never
0 or 1 — when nothing is comparable or there is no variation. No
pass/fail band is applied; that judgment is yours, with the counts
in front of you.</p>
{self._agreement_html("Original answers (before rework)", quality["original"])}
{self._agreement_html("Current answers (after rework)", quality)}
<h2>Disagreement list (original answers)</h2>
<table><tr><th>Task</th><th>Content</th><th>Answers</th>
<th>Adjudication</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
