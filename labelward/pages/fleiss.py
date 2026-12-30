"""Fleiss' kappa screen: many-rater agreement for the batch."""

from typing import TYPE_CHECKING, Protocol

from ..fleiss import FleissReport
from ..store_batches_types import BatchRow
from ..store_common import StoreError
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class FleissStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def fleiss_kappa(self, batch_id: int) -> FleissReport: ...


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _panel(value: int | None) -> str:
    return "undefined" if value is None else str(value)


class FleissPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> FleissStore: ...

    def fleiss_page(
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
        <p>Fleiss' kappa (Fleiss 1971,
        https://doi.org/10.1037/h0031619): chance-corrected
        agreement when three or more labelers rate the same tasks,
        over current answers. Fleiss fixed the number of raters
        per task; here each task's agreement uses its own rater
        count, because a real batch varies. Only tasks with three
        or more current label answers enter; tasks with fewer are
        counted below, excluded tasks are counted below, and gold
        tasks never enter. Kappa is undefined — never 0 or 1 —
        when no task qualifies or every included answer carries
        the same label. Beside it, Randolph's free-marginal
        multirater kappa (Randolph 2005, ERIC ED490661,
        https://files.eric.ed.gov/fulltext/ED490661.pdf) keeps
        the same observed agreement and sets expected agreement
        to 1/q, q the number of categories in the label set,
        including one nobody used: (observed - 1/q) / (1 - 1/q),
        undefined when no task qualifies or q is below 2. Also
        beside it, Conger's kappa (Conger 1980,
        https://doi.org/10.1037/0033-2909.88.2.322) keeps the same
        observed agreement but averages chance agreement over
        labeler pairs from each labeler's own category proportions
        instead of pooling them; it needs a fixed panel, so it is
        undefined unless the same three or more labelers rated
        every included task, with the panel size shown. Light's
        kappa (Light 1971, https://doi.org/10.1037/h0031643)
        averages Cohen's kappa over the labeler pairs of the
        same fixed panel, pair count shown; undefined when the
        panel varies or any pair's chance agreement is 1, never
        a mean over the remaining pairs. The unanimous-task
        count and share say on how many included tasks every
        answer carried the same label; the share is undefined
        when no task qualifies and a real 0 when none is
        unanimous. The median task agreement is the middle
        per-task agreement of the included tasks beside the
        observed mean, undefined when no task qualifies. No
        pass/fail band is applied; that judgment is yours, with
        the counts in front of you.
        <a href="/batch/{batch_id}/fleiss.csv">Download as CSV</a>
        (summary rows plus one row per label), or open the
        <a href="/batch/{batch_id}/fleiss/print"
        >Printable Fleiss' kappa</a> sheet.</p>
        """
        try:
            report = self.store.fleiss_kappa(batch_id)
        except StoreError as exc:
            return self.page(
                f"Fleiss' kappa — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        label_rows = "".join(
            f"<tr><td>{esc(row['label'])}</td>"
            f"<td>{row['assignments']}</td>"
            f"<td>{_fmt(row['share'])}</td></tr>"
            for row in report["per_label"]
        )
        body = (
            intro
            + f"""
        <table><tr><th>Measure</th><th>Value</th></tr>
        <tr><td>Tasks with 3+ current answers (included)</td>
        <td>{report["included_tasks"]}</td></tr>
        <tr><td>Tasks with fewer than three answers (not included)</td>
        <td>{report["fewer_than_three"]}</td></tr>
        <tr><td>Excluded tasks (not included)</td>
        <td>{report["excluded_tasks"]}</td></tr>
        <tr><td>Assignments on included tasks</td>
        <td>{report["assignments"]}</td></tr>
        <tr><td>Observed agreement</td>
        <td>{_fmt(report["observed"])}</td></tr>
        <tr><td>Median task agreement</td>
        <td>{_fmt(report["median_task_agreement"])}</td></tr>
        <tr><td>Expected agreement by chance</td>
        <td>{_fmt(report["expected"])}</td></tr>
        <tr><td>Fleiss' kappa</td><td>{_fmt(report["kappa"])}</td></tr>
        <tr><td>Categories in the label set (q)</td>
        <td>{report["categories"]}</td></tr>
        <tr><td>Randolph free-marginal kappa</td>
        <td>{_fmt(report["randolph_kappa"])}</td></tr>
        <tr><td>Conger panel labelers (fixed panel)</td>
        <td>{_panel(report["conger_panel_labelers"])}</td></tr>
        <tr><td>Conger expected agreement by chance</td>
        <td>{_fmt(report["conger_expected"])}</td></tr>
        <tr><td>Conger's kappa</td>
        <td>{_fmt(report["conger_kappa"])}</td></tr>
        <tr><td>Light pairs (fixed panel)</td>
        <td>{_panel(report["light_pairs"])}</td></tr>
        <tr><td>Light's kappa</td>
        <td>{_fmt(report["light_kappa"])}</td></tr>
        <tr><td>Unanimous tasks (every answer the same label)</td>
        <td>{report["unanimous_tasks"]}</td></tr>
        <tr><td>Unanimous share of included tasks</td>
        <td>{_fmt(report["unanimous_share"])}</td></tr>
        </table>
        <h2>Assignments per label (included tasks)</h2>
        <table><tr><th>Label</th><th>Assignments</th>
        <th>Share</th></tr>{label_rows}</table>
        """
        )
        return self.page(f"Fleiss' kappa — {batch['name']}", body, message, error)

    def fleiss_print_page(self, batch_id: int) -> bytes | None:
        """The report as a clean printed sheet: the same report
        as the screen and CSV, no form or navigation. A detection
        batch raises StoreError, refused by name like the CSV."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.fleiss_kappa(batch_id)
        label_rows = "".join(
            f"<tr><td>{esc(row['label'])}</td>"
            f"<td>{row['assignments']}</td>"
            f"<td>{_fmt(row['share'])}</td></tr>"
            for row in report["per_label"]
        )
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"Fleiss' kappa: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/fleiss">
Back to Fleiss' kappa</a>
<a href="/batch/{batch_id}/fleiss.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Fleiss' kappa</h1>
<p>Batch {esc(batch["name"])}.{archived} Chance-corrected
agreement when three or more labelers rate the same tasks
(Fleiss 1971, https://doi.org/10.1037/h0031619), over current
answers. Fleiss fixed the number of raters per task; here each
task's agreement uses its own rater count, because a real batch
varies. Only tasks with three or more current label answers
enter; tasks with fewer and excluded tasks are counted below,
and gold tasks never enter. Kappa is undefined — never 0 or 1 —
when no task qualifies or every included answer carries the
same label. Beside it, Randolph's free-marginal multirater
kappa (Randolph 2005, ERIC ED490661,
https://files.eric.ed.gov/fulltext/ED490661.pdf) keeps the same
observed agreement and sets expected agreement to 1/q, q the
number of categories in the label set, including one nobody
used: (observed - 1/q) / (1 - 1/q), undefined when no task
qualifies or q is below 2. Conger's kappa (Conger 1980,
https://doi.org/10.1037/0033-2909.88.2.322) averages chance
agreement over labeler pairs from each labeler's own category
proportions instead of pooling them; undefined unless the same
three or more labelers rated every included task, panel size
shown. Light's kappa (Light 1971,
https://doi.org/10.1037/h0031643) averages Cohen's kappa over
the labeler pairs of the same fixed panel, pair count shown;
undefined when the panel varies or any pair's chance agreement
is 1, never a mean over the remaining pairs. The unanimous-task
count and share say on how many included tasks every answer
carried the same label; the share is undefined when no task
qualifies and a real 0 when none is unanimous. The median
task agreement is the middle per-task agreement of the
included tasks beside the observed mean, undefined when no
task qualifies. No pass/fail band is applied.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Tasks with 3+ current answers (included)</td>
<td>{report["included_tasks"]}</td></tr>
<tr><td>Tasks with fewer than three answers (not included)</td>
<td>{report["fewer_than_three"]}</td></tr>
<tr><td>Excluded tasks (not included)</td>
<td>{report["excluded_tasks"]}</td></tr>
<tr><td>Assignments on included tasks</td>
<td>{report["assignments"]}</td></tr>
<tr><td>Observed agreement</td>
<td>{_fmt(report["observed"])}</td></tr>
<tr><td>Median task agreement</td>
<td>{_fmt(report["median_task_agreement"])}</td></tr>
<tr><td>Expected agreement by chance</td>
<td>{_fmt(report["expected"])}</td></tr>
<tr><td>Fleiss' kappa</td><td>{_fmt(report["kappa"])}</td></tr>
<tr><td>Categories in the label set (q)</td>
<td>{report["categories"]}</td></tr>
<tr><td>Randolph free-marginal kappa</td>
<td>{_fmt(report["randolph_kappa"])}</td></tr>
<tr><td>Conger panel labelers (fixed panel)</td>
<td>{_panel(report["conger_panel_labelers"])}</td></tr>
<tr><td>Conger expected agreement by chance</td>
<td>{_fmt(report["conger_expected"])}</td></tr>
<tr><td>Conger's kappa</td>
<td>{_fmt(report["conger_kappa"])}</td></tr>
<tr><td>Light pairs (fixed panel)</td>
<td>{_panel(report["light_pairs"])}</td></tr>
<tr><td>Light's kappa</td>
<td>{_fmt(report["light_kappa"])}</td></tr>
<tr><td>Unanimous tasks (every answer the same label)</td>
<td>{report["unanimous_tasks"]}</td></tr>
<tr><td>Unanimous share of included tasks</td>
<td>{_fmt(report["unanimous_share"])}</td></tr>
</table>
<h2>Assignments per label (included tasks)</h2>
<table><tr><th>Label</th><th>Assignments</th>
<th>Share</th></tr>{label_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
