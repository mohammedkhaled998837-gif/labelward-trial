"""Adjudication triage and uncertainty queue screens for a batch."""

from ..store_common import (
    StoreError,
)
from ..triage import TriageReport, criterion_label, criterion_names
from ..uncertainty import UncertaintyReport, exact_threshold_text
from .batches_quality_common import (
    BatchesQualityBaseMixin,
)
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


def _uncertainty_counts(report: UncertaintyReport) -> str:
    median = report["median_confidence"]
    median_text = "undefined" if median is None else f"{median:.4f}"
    return (
        f"{report['below']} of {report['tasks']} task(s) below "
        f"{exact_threshold_text(report['threshold'])}: scored {report['scored']}, "
        f"at or above {report['at_or_above']}, prediction with "
        f"no score {report['no_score']}, no prediction "
        f"{report['no_prediction']}, median scored confidence "
        f"{median_text}."
    )


class BatchesQualityQueuesPagesMixin(BatchesQualityBaseMixin):
    def triage_page(
        self,
        batch_id: int,
        order_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        count_report = self.store.disagreement_triage(batch_id)
        blocking = count_report["blocking_count"]
        share = count_report["blocking_percent"]
        share_text = "undefined" if share is None else f"{share:.2f}%"
        median = count_report["median_answers"]
        median_text = (
            "median active answers undefined"
            if median is None
            else f"median {median:.2f} active answers per blocking task"
        )
        report: TriageReport | None = None
        refusal = ""
        if order_text is not None and order_text.strip():
            try:
                report = self.store.disagreement_triage(batch_id, order_text)
            except StoreError as exc:
                refusal = f"<p>Refused: {esc(str(exc))}</p>"
        chosen = report["criterion"] if report else None
        radios = "".join(
            f'<label><input type="radio" name="order" value="{name}"'
            f"{' checked' if chosen == name else ''}> "
            f"{esc(criterion_label(name))}</label> "
            for name in criterion_names()
        )
        form = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p><strong>{blocking} disagreement(s) blocking delivery</strong>
        of {count_report["task_count"]} task(s) ({share_text}),
        {median_text}: current answers that disagree, with no
        adjudication and no
        exclusion. Agreed, adjudicated, single, awaiting, rework-open,
        and excluded tasks are not in this queue.</p>
        <p>Choose the order yourself; there is no default priority and
        no sourced ranking. Oldest means the earliest time the current
        disagreement became known (the latest active answer on the
        task). Label and labeler pair compare the sorted pair. Ties
        break by task id so the same choice always gives the same
        list. Nothing is ordered or exported before you choose.
        The share beside the count is blocking disagreements over
        every task in the batch, undefined when the batch has no
        tasks; no target share is applied. The median is the
        middle active-answer count per blocking task (mean of the
        two middle counts for an even number of blocking tasks;
        NIST/SEMATECH e-Handbook 1.3.5.1), each blocking task
        weighted equally, undefined with no blocking task; no
        typical answer count is applied.</p>
        <form method="get" action="/batch/{batch_id}/triage">
        {radios}
        <button type="submit">Order the queue</button></form>
        {refusal}
        """
        if report is None or chosen is None:
            return self.page(
                f"Adjudication triage — {batch['name']}", form, message, error
            )
        rows = (
            "".join(
                f"<tr><td>{row['rank']}</td>"
                f'<td><a href="/item/{row["item_id"]}">'
                f"{esc(row['external_id'])}</a></td>"
                f'<td dir="auto">{esc(row["content"][:90])}</td>'
                f"<td>{esc(row['answers'])}</td>"
                f"<td>{esc(row['label_pair'])}</td>"
                f"<td>{esc(row['labeler_pair'])}</td>"
                f"<td>{esc(row['disagreement_since'])}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No disagreements blocking delivery.</td></tr>'
        )
        body = (
            form
            + f"""
        <p>Order you chose: {esc(criterion_label(chosen))}.
        <a href="/batch/{batch_id}/triage.csv?order={chosen}">Download
        this queue as CSV</a> (same order, criterion on every row), or
        open the <a
        href="/batch/{batch_id}/triage/print?order={chosen}">Printable
        adjudication triage sheet</a>.</p>
        <table><tr><th>#</th><th>Task</th><th>Content</th>
        <th>Answers</th><th>Label pair</th><th>Labeler pair</th>
        <th>Disagreement since</th></tr>{rows}</table>
        """
        )
        return self.page(f"Adjudication triage — {batch['name']}", body, message, error)

    def triage_print_page(
        self, batch_id: int, order_text: str | None = None
    ) -> bytes | None:
        """The triage queue as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation.
        Without the lead's chosen order it refuses by name, like
        the CSV; there is no invented default priority."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.disagreement_triage(batch_id, order_text)
        chosen = report["criterion"]
        if chosen is None:
            raise StoreError(
                "choose a triage order first (oldest, label, or pair); "
                "there is no default and nothing was printed"
            )
        rows = (
            "".join(
                f"<tr><td>{row['rank']}</td>"
                f"<td>{esc(row['external_id'])}</td>"
                f'<td dir="auto">{esc(row["content"][:90])}</td>'
                f"<td>{esc(row['answers'])}</td>"
                f"<td>{esc(row['label_pair'])}</td>"
                f"<td>{esc(row['labeler_pair'])}</td>"
                f"<td>{esc(row['disagreement_since'])}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No disagreements blocking delivery.</td></tr>'
        )
        archived = archived_print_note(batch["archived_at"])
        share = report["blocking_percent"]
        share_text = "undefined" if share is None else f"{share:.2f}%"
        median = report["median_answers"]
        median_text = (
            "median active answers undefined"
            if median is None
            else f"median {median:.2f} active answers per blocking task"
        )
        body = (
            print_head(f"""Adjudication triage: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a
href="/batch/{batch_id}/triage?order={chosen}">
Back to Adjudication triage</a>
<a href="/batch/{batch_id}/triage.csv?order={chosen}">
Download this queue as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable adjudication triage</h1>
<p>Batch {esc(batch["name"])}.{archived}
{report["blocking_count"]} disagreement(s) blocking delivery
of {report["task_count"]} task(s) ({share_text}),
{median_text}: current answers that disagree, with no
adjudication and no
exclusion. Agreed, adjudicated, single, awaiting, rework-open,
and excluded tasks are not in this queue. Order you chose:
{esc(criterion_label(chosen))}. There is no default priority and
no sourced ranking; ties break by task id so the same choice
always gives the same list.</p>
<table><tr><th>#</th><th>Task</th><th>Content</th>
<th>Answers</th><th>Label pair</th><th>Labeler pair</th>
<th>Disagreement since</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def uncertainty_page(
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
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Model predictions imported with this batch are stored
        apart from labeler work and never enter agreement or
        finals. Per task the lowest scored prediction decides.
        The queue lists tasks whose confidence is strictly below
        a threshold <strong>you</strong> enter; there is
        no default and no sourced value. A prediction with no
        recorded score is counted and never queued on a guessed
        confidence. Beside the counts stands the median scored
        confidence over scored tasks (NIST/SEMATECH e-Handbook
        1.3.5.1), undefined when no task is scored; no confidence
        band is applied.</p>
        <form method="get" action="/batch/{batch_id}/uncertainty">
        <label>Confidence threshold (above 0, at most 1)
        <input name="threshold" value="{esc(threshold_text or "")}"></label>
        <button type="submit">Build queue</button></form>
        """
        if threshold_text is None or not threshold_text.strip():
            return self.page(
                f"Prediction uncertainty — {batch['name']}", form, message, error
            )
        try:
            report = self.store.uncertainty_queue(batch_id, threshold_text)
        except StoreError as exc:
            return self.page(
                f"Prediction uncertainty — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        rows = (
            "".join(
                f"<tr><td>{row['confidence']:.4f}</td>"
                f'<td><a href="/item/{row["item_id"]}">'
                f"{esc(row['external_id'])}</a></td>"
                f"<td>{esc(row['predicted_label'])}</td>"
                f"<td>{esc(row['model_version'])}</td>"
                f'<td dir="auto">{esc(row["text"][:90])}</td></tr>'
                for row in report["rows"]
            )
            or '<tr><td colspan="5">No task below your threshold.</td></tr>'
        )
        chosen = exact_threshold_text(report["threshold"])
        body = (
            form
            + f"""
        <p>{_uncertainty_counts(report)}
        <a href="/batch/{batch_id}/uncertainty.csv?threshold={chosen}">
        Download CSV</a> (threshold and median on every row).
        <a
        href="/batch/{batch_id}/uncertainty/print?threshold={chosen}"
        >Printable uncertainty queue sheet</a>.</p>
        <table><tr><th>Confidence</th><th>Task</th>
        <th>Predicted label</th><th>Model</th><th>Text</th></tr>
        {rows}</table>
        """
        )
        return self.page(
            f"Prediction uncertainty — {batch['name']}", body, message, error
        )

    def uncertainty_print_page(
        self, batch_id: int, threshold_text: str | None = None
    ) -> bytes | None:
        """The queue as a clean printed sheet: the same report as
        the screen and CSV, no form or navigation. Without the
        lead's threshold the store refuses by name, like the CSV;
        there is no invented default."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.uncertainty_queue(batch_id, threshold_text)
        rows = (
            "".join(
                f"<tr><td>{row['confidence']:.4f}</td>"
                f"<td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['predicted_label'])}</td>"
                f"<td>{esc(row['model_version'])}</td>"
                f'<td dir="auto">{esc(row["text"][:90])}</td></tr>'
                for row in report["rows"]
            )
            or '<tr><td colspan="5">No task below your threshold.</td></tr>'
        )
        archived = archived_print_note(batch["archived_at"])
        counts = _uncertainty_counts(report)
        chosen = exact_threshold_text(report["threshold"])
        body = (
            print_head(f"""Prediction uncertainty queue: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a
href="/batch/{batch_id}/uncertainty?threshold={chosen}">
Back to Prediction uncertainty queue</a>
<a
href="/batch/{batch_id}/uncertainty.csv?threshold={chosen}">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable prediction uncertainty queue</h1>
<p>Batch {esc(batch["name"])}.{archived} Model predictions are
stored apart from labeler work and never enter agreement or finals;
per task the lowest scored prediction decides. The queue lists
tasks whose confidence is strictly below the threshold you entered,
least confident first; there is no default and no sourced value. A
prediction with no recorded score is counted and never queued on a
guessed confidence.</p>
<p>{counts}</p>
<table><tr><th>Confidence</th><th>Task</th>
<th>Predicted label</th><th>Model</th><th>Text</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
