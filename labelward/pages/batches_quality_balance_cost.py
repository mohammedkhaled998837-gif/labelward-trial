"""Label balance and cost-per-task screens for a batch."""

from decimal import Decimal
from urllib.parse import urlencode

from ..balance import BalanceReport
from ..cost_per_task import CostPerTaskReport
from ..store_common import (
    StoreError,
)
from .batches_quality_common import (
    BatchesQualityBaseMixin,
)
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


def _entropy_text(report: BalanceReport) -> str:
    """Entropy line shared by screen and print, undefined named."""

    def fmt(value: float | None) -> str:
        return "undefined" if value is None else f"{value:.4f}"

    return (
        f"Spread of the finals: Shannon entropy "
        f"{fmt(report['entropy_bits'])} bits "
        f"(Shannon 1948, H = -sum p log2 p over the "
        f"{report['labels_present']} label(s) present), effective "
        f"labels {fmt(report['effective_labels'])} (2^H), Pielou "
        f"evenness {fmt(report['normalized_entropy'])} "
        "(normalized entropy H/log2(k), the observed entropy as a "
        "share of the maximum for the labels present; Pielou "
        "1966); undefined with no finals and with one label "
        "present. Simpson diversity "
        f"{fmt(report['simpson_diversity'])} (Gini-Simpson "
        "1 - sum p^2 over labels present; Simpson 1949), inverse "
        f"Simpson {fmt(report['inverse_simpson'])} "
        "(1 / sum p^2); undefined with no finals. Brillouin "
        f"diversity {fmt(report['brillouin_diversity'])} bits "
        "((log2(N!) - sum log2(ni!)) / N over labels present, the "
        "finals as the whole finite collection; Brillouin 1956); "
        "undefined with no finals. Margalef richness "
        f"{fmt(report['margalef_richness'])} ((S - 1) / ln(N) over "
        "labels present, richness scaled by the log of the final "
        "total; Margalef 1958); undefined with no finals and at "
        "one final. Menhinick richness "
        f"{fmt(report['menhinick_richness'])} (S / sqrt(N) over "
        "labels present, richness scaled by the square root of "
        "the final total; Menhinick 1964); undefined with no "
        "finals. Bias-corrected Chao1 richness estimate "
        f"{fmt(report['chao1_richness'])} (S + f1(f1-1)/(2(f2+1)), "
        "S labels present, f1 labels with one final and f2 "
        "labels with two, estimating labels the finals may "
        "not have shown yet; Chao 1984); undefined with no "
        "finals. Fisher's alpha "
        f"{fmt(report['fisher_alpha'])} (the alpha solving "
        "S = alpha ln(1 + N/alpha), S labels present and N "
        "the final total, log-series diversity; Fisher, "
        "Corbet and Williams 1943); undefined with no finals "
        "and when every final is its own label. Good's sample "
        f"coverage estimate {fmt(report['good_coverage'])} "
        "(1 - f1/N, f1 labels with one final and N the final "
        "total, the share of the next final expected to carry "
        "a label already seen; Good 1953); undefined with no "
        "finals. Berger-Parker "
        f"dominance {fmt(report['berger_parker_dominance'])} "
        "(largest final count / final total, the share held by "
        "the commonest label; Berger and Parker 1970); "
        "undefined with no finals. McIntosh "
        f"evenness {fmt(report['mcintosh_evenness'])} "
        "((N - sqrt(sum ni^2)) / (N - N/sqrt(S)), S labels "
        "present and N the final total, how evenly the finals "
        "spread over the labels present; McIntosh 1967); "
        "undefined with no finals and with one label present. "
        "Simpson "
        f"evenness {fmt(report['simpson_evenness'])} "
        "((1 / sum p^2) / S, inverse Simpson over the labels "
        "present, the effective label count as a share of "
        "the labels present; Simpson 1949, Magurran 2004); "
        "undefined with no finals. Heip "
        f"evenness {fmt(report['heip_evenness'])} "
        "((effective labels - 1) / (S - 1), the Shannon "
        "effective count rescaled between one label and "
        "all S labels present; Heip 1974); undefined "
        "with no finals and with one label present. "
        "Buzas-Gibson "
        f"evenness {fmt(report['buzas_gibson_evenness'])} "
        "(effective labels / S, the Shannon effective "
        "count as a share of the labels present; Buzas "
        "and Gibson 1969); undefined with no finals. "
        "Median final label share "
        f"{fmt(report['median_final_share_percent'])}% "
        "(the middle final share percent over the labels "
        "present, the mean of the two middle shares for an "
        "even count; NIST/SEMATECH e-Handbook 1.3.5.1); a "
        "target-only label stays out of the median, "
        "undefined with no finals, and a real 100.0000% "
        "with one label present. "
        "No balanced/unbalanced band is "
        "applied; that judgment is yours, with the counts in front "
        "of you."
    )


class BatchesQualityBalanceCostPagesMixin(BatchesQualityBaseMixin):
    def balance_page(
        self,
        batch_id: int,
        targets_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report: BalanceReport | None = None
        refusal = ""
        try:
            report = self.store.label_balance(batch_id, targets_text)
        except StoreError as exc:
            refusal = f"<p>Refused: {esc(str(exc))}</p>"
            report = self.store.label_balance(batch_id)

        def cell(value: Decimal | None, spec: str, prefix: str = "") -> str:
            return "" if value is None else prefix + format(value, spec)

        rows = (
            "".join(
                f"<tr><td>{esc(row['label'])}</td>"
                f"<td>{row['final_count']}</td>"
                f"<td>{row['final_share_percent']:.4f}%</td>"
                f"<td>{cell(row['target_percent'], 'f')}"
                f"{'%' if row['target_percent'] is not None else ''}</td>"
                f"<td>{cell(row['expected_count'], '.4f', 'expected ')}</td>"
                f"<td>{cell(row['delta_count'], '+.4f')}</td>"
                f"<td>{cell(row['delta_percent_points'], '+.4f')}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No finals yet.</td></tr>'
        )
        download = ""
        if report["targets_entered"]:
            query = urlencode({"targets": targets_text or ""})
            download = (
                f'<p><a href="/batch/{batch_id}/balance.csv?{query}">'
                "Download this comparison as CSV</a>, or open the "
                f'<a href="/batch/{batch_id}/balance/print?{query}">'
                "Printable label balance sheet</a>.</p>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Final distribution ({esc(report["basis"])}, total
        {report["final_total"]}) against target shares
        <strong>you</strong> enter, one <code>label=percent</code> line
        per label, summing to 100. There is no default target and no
        sourced balance, so nothing is compared or exported before
        you enter yours. A final label with no target line and a
        target label with no finals both stay in the table.</p>
        <p>{_entropy_text(report)}</p>
        <form method="get" action="/batch/{batch_id}/balance">
        <label>Target shares (percent)
        <textarea name="targets" rows="4" cols="30">
        {esc(targets_text or "")}</textarea></label>
        <button type="submit">Compare</button></form>
        {refusal}
        {download}
        <table><tr><th>Label</th><th>Final count</th><th>Final share</th>
        <th>Target</th><th>Expected</th><th>Delta count</th>
        <th>Delta percentage points</th></tr>{rows}</table>
        """
        return self.page(f"Label balance — {batch['name']}", body, message, error)

    def balance_print_page(
        self, batch_id: int, targets_text: str | None = None
    ) -> bytes | None:
        """The balance comparison as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation. No
        target is invented: without entered targets it refuses by
        name, like the CSV. An archived batch prints named archived."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.label_balance(batch_id, targets_text)
        if not report["targets_entered"]:
            raise StoreError(
                "no target shares entered; enter label=percent lines "
                "summing to 100 before printing the comparison"
            )

        def cell(value: Decimal | None, spec: str, prefix: str = "") -> str:
            return "" if value is None else prefix + format(value, spec)

        entry_rows = "".join(
            f"<tr><td>{esc(row['label'])}</td>"
            f"<td>{row['final_count']}</td>"
            f"<td>{row['final_share_percent']:.4f}%</td>"
            f"<td>{cell(row['target_percent'], 'f')}"
            f"{'%' if row['target_percent'] is not None else ''}</td>"
            f"<td>{cell(row['expected_count'], '.4f', 'expected ')}</td>"
            f"<td>{cell(row['delta_count'], '+.4f')}</td>"
            f"<td>{cell(row['delta_percent_points'], '+.4f')}</td></tr>"
            for row in report["rows"]
        )
        if not report["final_total"]:
            entry_rows += '<tr><td colspan="7">No finals yet.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        query = urlencode({"targets": targets_text or ""})
        body = (
            print_head(f"""Label balance sheet: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/balance?{query}">
Back to Label balance</a>
<a href="/batch/{batch_id}/balance.csv?{query}">
Download this comparison as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable label balance</h1>
<p>Batch {esc(batch["name"])}.{archived} Final distribution
({esc(report["basis"])}, total {report["final_total"]}) against
target shares entered by the leader, one label=percent line per
label, summing to 100. There is no default target and no sourced
balance. A final label with no target line and a target label with
no finals both stay in the table.</p>
<p>{_entropy_text(report)}</p>
<table><tr><th>Label</th><th>Final count</th><th>Final share</th>
<th>Target</th><th>Expected</th><th>Delta count</th>
<th>Delta percentage points</th></tr>{entry_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def cost_per_task_page(
        self,
        batch_id: int,
        statement_ids: list[int] | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        selected = statement_ids or []
        report: CostPerTaskReport | None = None
        refusal = ""
        try:
            report = self.store.cost_per_task(batch_id, selected)
        except StoreError as exc:
            refusal = f"<p>Refused: {esc(str(exc))}</p>"
            report = self.store.cost_per_task(batch_id, [])
        boxes = (
            "".join(
                f'<label><input type="checkbox" name="statement" '
                f'value="{statement["id"]}"'
                f"{' checked' if statement['id'] in selected else ''}> "
                f"Statement {statement['id']}: "
                f"{esc(statement['period_start'])} to "
                f"{esc(statement['period_end'])}, "
                f"{esc(statement['total_pay'])} "
                f"{esc(statement['currency'])}"
                f"{' (cancelled)' if statement['cancelled_at'] else ''}"
                "</label><br>"
                for statement in self.store.list_wage_statements()
            )
            or "<p>No wage statements yet; create one under Hours and pay.</p>"
        )
        result = ""
        if report["statements"]:
            cost = report["cost_per_final_task"]
            cost_text = (
                "undefined (no final tasks yet)"
                if cost is None
                else f"{cost:.4f} {esc(report['currency'] or '')}"
            )
            median_share = report["median_selected_share_percent"]
            median_share_text = (
                "undefined" if median_share is None else f"{median_share:f}%"
            )
            query = "&".join(f"statement={i}" for i in selected)
            shares = "".join(
                f"<li>Statement {row['statement_id']}: "
                f"{row['total_pay']:f} {esc(row['currency'])} — "
                + (
                    "share undefined (selected pay is zero)"
                    if row["share_percent"] is None
                    else f"{row['share_percent']:f}% of selected pay"
                )
                + "</li>"
                for row in report["statements"]
            )
            result = f"""
        <p>Selected pay {report["total_pay"]:f}
        {esc(report["currency"] or "")} over
        {report["final_total"]} final task(s):
        <strong>cost per final task {cost_text}</strong>
        (Decimal, half-up to 4 places; the inputs above are exact).
        Each statement's share of the selected pay is half-up to
        2 places; median share {median_share_text}
        (the middle share, or the mean of the two middle
        shares for an even count, NIST/SEMATECH e-Handbook
        1.3.5.1; undefined when no share is defined,
        and no typical share is invented):</p>
        <ul>{shares}</ul>
        <p><a href="/batch/{batch_id}/cost-per-task.csv?{query}">
        Download as CSV</a>
        <a href="/batch/{batch_id}/cost-per-task/print?{query}">
        Printable cost per final task page</a>.</p>
            """
        body = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>This batch has {report["final_total"]} final task(s).
        Select the wage statements that paid for this work:
        cost per final task is their total pay divided by the
        final tasks. There is no default selection, because no
        source can know which pay period belongs to this batch,
        so nothing is computed or exported before you select.
        Cancelled statements and mixed currencies are refused by
        name rather than counted or converted at an invented rate.</p>
        <form method="get" action="/batch/{batch_id}/cost-per-task">
        {boxes}
        <button type="submit">Compute</button></form>
        {refusal}
        {result}
        """
        return self.page(f"Cost per final task — {batch['name']}", body, message, error)

    def cost_per_task_print_page(
        self, batch_id: int, statement_ids: list[int]
    ) -> bytes | None:
        """The cost report as a clean printed sheet: the same report
        as the screen and CSV, no form or navigation. An empty
        selection, a cancelled statement, or mixed currencies raise
        StoreError, refused by name like the CSV."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        if not statement_ids:
            raise StoreError(
                "select at least one wage statement first; there is "
                "no default selection and nothing was printed"
            )
        report = self.store.cost_per_task(batch_id, statement_ids)
        rows = "".join(
            f"<tr><td>{row['statement_id']}</td>"
            f"<td>{esc(row['period_start'])} to "
            f"{esc(row['period_end'])}</td>"
            f"<td>{esc(row['total_hours'])}</td>"
            f"<td>{row['total_pay']:f} {esc(row['currency'])}</td>"
            "<td>"
            + (
                "undefined (selected pay is zero)"
                if row["share_percent"] is None
                else f"{row['share_percent']:f}%"
            )
            + "</td></tr>"
            for row in report["statements"]
        )
        cost = report["cost_per_final_task"]
        cost_text = (
            "undefined (no final tasks yet)"
            if cost is None
            else f"{cost:.4f} {esc(report['currency'] or '')}"
        )
        median_share = report["median_selected_share_percent"]
        median_share_text = (
            "undefined" if median_share is None else f"{median_share:f}%"
        )
        query = "&".join(f"statement={i}" for i in statement_ids)
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Cost per final task: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/cost-per-task?{query}">
Back to Cost per final task</a>
<a href="/batch/{batch_id}/cost-per-task.csv?{query}">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable cost per final task</h1>
<p>Batch {esc(batch["name"])}.{archived} Selected pay
{report["total_pay"]:f} {esc(report["currency"] or "")} over
{report["final_total"]} final task(s):
<strong>cost per final task {cost_text}</strong>
(Decimal, half-up to 4 places; the inputs below are exact).
The statements below are the ones selected for this batch; there
is no default selection, and a batch with no finals is
<strong>undefined</strong>, never 0.</p>
<table><tr><th>Statement</th><th>Period</th><th>Total hours</th>
<th>Total pay</th><th>Share of selected pay</th></tr>{rows}</table>
<p>Each share is that statement's pay over the selected total,
half-up to 2 places; a zero selected total is undefined. The
median share {median_share_text} is the middle share, or the
mean of the two middle shares for an even count (NIST/SEMATECH
e-Handbook 1.3.5.1); undefined when no share is defined, and no
typical share is invented.</p>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
