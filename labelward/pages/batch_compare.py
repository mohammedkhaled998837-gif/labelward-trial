"""Batch compare screen: two batches' quality side by side."""

from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..batch_compare import CompareReport
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class CompareStore(Protocol):
    def list_batches(self) -> list[BatchRow]: ...

    def batch_compare(self, left_id: int, right_id: int) -> CompareReport: ...


def _percent(value: object) -> str:
    return "undefined" if value is None else f"{format(value, 'f')}%"


def _measure(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _median(value: Fraction | None, signed: bool = False) -> str:
    if value is None:
        return "undefined"
    number = value.numerator / value.denominator
    return f"{number:+.2f}" if signed else f"{number:.2f}"


class BatchComparePagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> CompareStore: ...

    def batch_compare_page(
        self,
        left_id: int | None,
        right_id: int | None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        batches = self.store.list_batches()

        def options() -> str:
            rows = "".join(
                f'<option value="{b["id"]}">{esc(b["name"])}</option>' for b in batches
            )
            return '<option value="">choose a batch</option>' + rows

        body = f"""
        <p>Compare two batches' quality side by side: choose the
        left and right batch yourself — nothing is preselected and
        no winner is declared. Agreement is agreed over compared
        double-labeled tasks; kappa is Cohen's kappa for the single
        labeler pair, alpha is Krippendorff's alpha. A zero
        denominator or no variation is undefined, never 0, and the
        difference (right minus left) against an undefined side is
        undefined too. Final share is final tasks over all tasks;
        adjudication share is adjudications over all tasks;
        open rework share is open rework over all tasks. Beside the
        pair count, each side shows the median compared tasks
        per labeler pair in that batch: the middle per-pair
        compared count, or the mean of the two middle counts
        for an even pair count, each compared pair weighted
        equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch
        with no compared pair is undefined, never 0, and no
        typical compared count is imposed.</p>
        <form method="get" action="/batch-compare">
        <label>Left batch <select name="left" required>{options()}</select></label>
        <label>Right batch <select name="right" required>{options()}</select></label>
        <button type="submit">Compare</button></form>
        """
        if left_id is not None and right_id is not None:
            report = self.store.batch_compare(left_id, right_id)
            left, right, diff = report["left"], report["right"], report["difference"]

            def row(label: str, left_text: str, right_text: str, diff_text: str) -> str:
                return (
                    f"<tr><td>{esc(label)}</td><td>{esc(left_text)}</td>"
                    f"<td>{esc(right_text)}</td><td>{esc(diff_text)}</td></tr>"
                )

            body += f"""
            <p><a href="/batch-compare.csv?left={left_id}&amp;right={right_id}">
            Download this comparison as CSV</a>
            <a href="/batch-compare/print?left={left_id}&amp;right={right_id}">
            Printable comparison</a>.</p>
            <table><tr><th>Measure</th>
            <th>Left: {esc(left["name"])}</th>
            <th>Right: {esc(right["name"])}</th>
            <th>Difference (right - left)</th></tr>
            {row("Tasks", str(left["tasks"]), str(right["tasks"]), str(diff["tasks"]))}
            {
                row(
                    "Agreed / compared",
                    f"{left['agreed']}/{left['compared']}",
                    f"{right['agreed']}/{right['compared']}",
                    f"{diff['agreed']:+d}/{diff['compared']:+d}",
                )
            }
            {
                row(
                    "Agreement",
                    _percent(left["agreement_percent"]),
                    _percent(right["agreement_percent"]),
                    _percent(diff["agreement_percent"]),
                )
            }
            {
                row(
                    "Cohen's kappa",
                    _measure(left["kappa"]),
                    _measure(right["kappa"]),
                    _measure(diff["kappa"]),
                )
            }
            {
                row(
                    "Krippendorff's alpha",
                    _measure(left["alpha"]),
                    _measure(right["alpha"]),
                    _measure(diff["alpha"]),
                )
            }
            {
                row(
                    "Final tasks",
                    str(left["final"]),
                    str(right["final"]),
                    str(diff["final"]),
                )
            }
            {
                row(
                    "Final share",
                    _percent(left["final_percent"]),
                    _percent(right["final_percent"]),
                    _percent(diff["final_percent"]),
                )
            }
            {
                row(
                    "Tasks with no final",
                    str(left["no_final"]),
                    str(right["no_final"]),
                    str(diff["no_final"]),
                )
            }
            {
                row(
                    "Adjudications",
                    str(left["adjudications"]),
                    str(right["adjudications"]),
                    str(diff["adjudications"]),
                )
            }
            {
                row(
                    "Adjudication share",
                    _percent(left["adjudication_percent"]),
                    _percent(right["adjudication_percent"]),
                    _percent(diff["adjudication_percent"]),
                )
            }
            {
                row(
                    "Open rework",
                    str(left["open_rework"]),
                    str(right["open_rework"]),
                    str(diff["open_rework"]),
                )
            }
            {
                row(
                    "Open rework share",
                    _percent(left["open_rework_percent"]),
                    _percent(right["open_rework_percent"]),
                    _percent(diff["open_rework_percent"]),
                )
            }
            {
                row(
                    "Labeler pairs",
                    str(left["pairs"]),
                    str(right["pairs"]),
                    str(diff["pairs"]),
                )
            }
            {
                row(
                    "Median compared per pair",
                    _median(left["median_compare_compared_per_pair"]),
                    _median(right["median_compare_compared_per_pair"]),
                    _median(diff["median_compare_compared_per_pair"], signed=True),
                )
            }
            </table>
            """
        return self.page("Batch compare", body, message, error)

    def batch_compare_print_page(self, left_id: int, right_id: int) -> bytes:
        """The comparison as a clean printed sheet: same report as
        the screen and CSV, no form or navigation, no winner."""
        report = self.store.batch_compare(left_id, right_id)
        left, right, diff = report["left"], report["right"], report["difference"]

        def row(label: str, left_text: str, right_text: str, diff_text: str) -> str:
            return (
                f"<tr><td>{esc(label)}</td><td>{esc(left_text)}</td>"
                f"<td>{esc(right_text)}</td><td>{esc(diff_text)}</td></tr>"
            )

        rows = "".join(
            [
                row(
                    "Tasks", str(left["tasks"]), str(right["tasks"]), str(diff["tasks"])
                ),
                row(
                    "Agreed / compared",
                    f"{left['agreed']}/{left['compared']}",
                    f"{right['agreed']}/{right['compared']}",
                    f"{diff['agreed']:+d}/{diff['compared']:+d}",
                ),
                row(
                    "Agreement",
                    _percent(left["agreement_percent"]),
                    _percent(right["agreement_percent"]),
                    _percent(diff["agreement_percent"]),
                ),
                row(
                    "Cohen's kappa",
                    _measure(left["kappa"]),
                    _measure(right["kappa"]),
                    _measure(diff["kappa"]),
                ),
                row(
                    "Krippendorff's alpha",
                    _measure(left["alpha"]),
                    _measure(right["alpha"]),
                    _measure(diff["alpha"]),
                ),
                row(
                    "Final tasks",
                    str(left["final"]),
                    str(right["final"]),
                    str(diff["final"]),
                ),
                row(
                    "Final share",
                    _percent(left["final_percent"]),
                    _percent(right["final_percent"]),
                    _percent(diff["final_percent"]),
                ),
                row(
                    "Tasks with no final",
                    str(left["no_final"]),
                    str(right["no_final"]),
                    str(diff["no_final"]),
                ),
                row(
                    "Adjudications",
                    str(left["adjudications"]),
                    str(right["adjudications"]),
                    str(diff["adjudications"]),
                ),
                row(
                    "Adjudication share",
                    _percent(left["adjudication_percent"]),
                    _percent(right["adjudication_percent"]),
                    _percent(diff["adjudication_percent"]),
                ),
                row(
                    "Open rework",
                    str(left["open_rework"]),
                    str(right["open_rework"]),
                    str(diff["open_rework"]),
                ),
                row(
                    "Open rework share",
                    _percent(left["open_rework_percent"]),
                    _percent(right["open_rework_percent"]),
                    _percent(diff["open_rework_percent"]),
                ),
                row(
                    "Labeler pairs",
                    str(left["pairs"]),
                    str(right["pairs"]),
                    str(diff["pairs"]),
                ),
                row(
                    "Median compared per pair",
                    _median(left["median_compare_compared_per_pair"]),
                    _median(right["median_compare_compared_per_pair"]),
                    _median(diff["median_compare_compared_per_pair"], signed=True),
                ),
            ]
        )
        body = (
            print_head(
                f"Batch compare: {esc(left['name'])} / {esc(right['name'])}", "56rem"
            )
            + f"""\
<p class="no-print"><a href="/batch-compare?left={left_id}&amp;right={right_id}">
Back to batch compare</a>
<a href="/batch-compare.csv?left={left_id}&amp;right={right_id}">
Download this comparison as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Batch compare</h1>
<p>Left: {esc(left["name"])}. Right: {esc(right["name"])}. The two
batches' quality side by side from the same records the compare
screen shows; no winner is declared. Agreement is agreed over
compared double-labeled tasks; kappa is Cohen's kappa for the single
labeler pair, alpha is Krippendorff's alpha. A zero denominator or
no variation is undefined, never 0, and the difference (right minus
left) against an undefined side is undefined too. Final share
is final tasks over all tasks; adjudication share is
adjudications over all tasks; open rework share is open
rework over all tasks. Beside the pair count, each side
shows the median compared tasks per labeler pair in that
batch: the middle per-pair compared count, or the mean of
the two middle counts for an even pair count, each compared
pair weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
batch with no compared pair is undefined, never 0, and no
typical compared count is imposed.</p>
<table><tr><th>Measure</th><th>Left: {esc(left["name"])}</th>
<th>Right: {esc(right["name"])}</th>
<th>Difference (right - left)</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
