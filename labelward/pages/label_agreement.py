"""Per-label agreement screen: which label drives disagreement."""

from typing import TYPE_CHECKING, Protocol

from ..label_agreement import LabelAgreementReport
from ..store_batches_types import BatchRow
from ..store_common import StoreError
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class LabelAgreementStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def label_agreement(self, batch_id: int) -> LabelAgreementReport: ...


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _fmt_count(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.2f}"


class LabelAgreementPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelAgreementStore: ...

    def label_agreement_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        intro = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Per-label agreement: which label drives disagreement,
        over current answers on tasks with two or more answers.
        Every pair of answers counts once. For each label, pairs
        split into both-this-label and mixed (one answer this
        label, the other different); the rate is both divided by
        both plus mixed — when a pair touches the label, how often
        the other answer agrees with it. A label no pair touches
        is undefined, never 0; a label touched only by mixed pairs
        has a real rate of 0. The median label rate is the middle
        defined per-label rate (mean of the two middle rates for
        an even count), each defined label weighing equally
        however many pairs touch it; undefined labels stay out,
        and with no defined rate it is undefined, never 0.
        The median assignments per label beside it is the middle
        assignment count over every label in the label set (mean
        of the two middle counts for an even count), each label
        weighing equally including a real zero for an unused
        label, after NIST/SEMATECH e-Handbook 1.3.5.1; with no
        labels it is undefined, never 0, and no typical
        assignments-per-label count is invented.
        Tasks with fewer than two answers
        and excluded tasks are counted below, and gold tasks never
        enter. No pass/fail band is applied; that judgment is
        yours, with the counts in front of you.
        <a href="/batch/{batch_id}/label-agreement.csv">Download
        as CSV</a> (one row per label), or open the
        <a href="/batch/{batch_id}/label-agreement/print"
        >Printable per-label agreement</a> sheet.</p>
        """
        try:
            report = self.store.label_agreement(batch_id)
        except StoreError as exc:
            return self.page(
                f"Per-label agreement — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        label_rows = "".join(
            f"<tr><td>{esc(row['label'])}</td>"
            f"<td>{row['assignments']}</td>"
            f"<td>{row['tasks_touched']}</td>"
            f"<td>{row['both_pairs']}</td>"
            f"<td>{row['mixed_pairs']}</td>"
            f"<td>{_fmt(row['rate'])}</td></tr>"
            for row in report["per_label"]
        )
        body = (
            intro
            + f"""
        <table><tr><th>Measure</th><th>Value</th></tr>
        <tr><td>Tasks with 2+ current answers (included)</td>
        <td>{report["included_tasks"]}</td></tr>
        <tr><td>Tasks with fewer than two answers (not included)</td>
        <td>{report["fewer_than_two"]}</td></tr>
        <tr><td>Excluded tasks (not included)</td>
        <td>{report["excluded_tasks"]}</td></tr>
        <tr><td>Answer pairs</td><td>{report["pairs"]}</td></tr>
        <tr><td>Same-label pairs</td>
        <td>{report["same_pairs"]}</td></tr>
        <tr><td>Overall pair agreement</td>
        <td>{_fmt(report["overall_rate"])}</td></tr>
        <tr><td>Median label rate</td>
        <td>{_fmt(report["median_label_rate"])}</td></tr>
        <tr><td>Median assignments per label</td>
        <td>{_fmt_count(report["median_label_assignments"])}</td></tr>
        </table>
        <h2>Agreement per label (included tasks)</h2>
        <table><tr><th>Label</th><th>Assignments</th>
        <th>Tasks touched</th><th>Both pairs</th>
        <th>Mixed pairs</th><th>Rate</th></tr>{label_rows}</table>
        """
        )
        return self.page(f"Per-label agreement — {batch['name']}", body, message, error)

    def label_agreement_print_page(self, batch_id: int) -> bytes | None:
        """The breakdown as a clean printed sheet: the same report
        as the screen and CSV, no form or navigation. A detection
        batch raises StoreError, refused by name like the CSV."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.label_agreement(batch_id)
        label_rows = "".join(
            f"<tr><td>{esc(row['label'])}</td>"
            f"<td>{row['assignments']}</td>"
            f"<td>{row['tasks_touched']}</td>"
            f"<td>{row['both_pairs']}</td>"
            f"<td>{row['mixed_pairs']}</td>"
            f"<td>{_fmt(row['rate'])}</td></tr>"
            for row in report["per_label"]
        )
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"Per-label agreement: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/label-agreement">
Back to per-label agreement</a>
<a href="/batch/{batch_id}/label-agreement.csv">
Download this breakdown as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Per-label agreement</h1>
<p>Batch {esc(batch["name"])}.{archived} Which label drives
disagreement, over current answers on tasks with two or more
answers: every pair of answers counts once, and for each label the
rate is both-this-label pairs divided by both plus mixed pairs.
A label no pair touches is undefined, never 0; a label touched
only by mixed pairs has a real rate of 0.0000. The median label
rate is the middle defined per-label rate (mean of the two middle
rates for an even count), each defined label weighing equally
however many pairs touch it; undefined labels stay out, and with
no defined rate it is undefined, never 0. The median
assignments per label beside it is the middle assignment count
over every label in the label set (mean of the two middle
counts for an even count), each label weighing equally
including a real zero for an unused label, after
NIST/SEMATECH e-Handbook 1.3.5.1; with no labels it is
undefined, never 0, and no typical assignments-per-label count
is invented. Gold tasks never
enter, and no pass/fail band is applied.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Tasks with 2+ current answers (included)</td>
<td>{report["included_tasks"]}</td></tr>
<tr><td>Tasks with fewer than two answers (not included)</td>
<td>{report["fewer_than_two"]}</td></tr>
<tr><td>Excluded tasks (not included)</td>
<td>{report["excluded_tasks"]}</td></tr>
<tr><td>Answer pairs</td><td>{report["pairs"]}</td></tr>
<tr><td>Same-label pairs</td><td>{report["same_pairs"]}</td></tr>
<tr><td>Overall pair agreement</td>
<td>{_fmt(report["overall_rate"])}</td></tr>
<tr><td>Median label rate</td>
<td>{_fmt(report["median_label_rate"])}</td></tr>
<tr><td>Median assignments per label</td>
<td>{_fmt_count(report["median_label_assignments"])}</td></tr>
</table>
<h2>Agreement per label (included tasks)</h2>
<table><tr><th>Label</th><th>Assignments</th>
<th>Tasks touched</th><th>Both pairs</th>
<th>Mixed pairs</th><th>Rate</th></tr>{label_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
