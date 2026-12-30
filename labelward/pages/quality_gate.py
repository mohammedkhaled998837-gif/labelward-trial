"""Quality gate screen: leader threshold, batch pass/fail verdict."""

from typing import TYPE_CHECKING, Protocol

from ..quality_gate import GateReport, GateRow
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import register_row_actions


class GateStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def quality_gate(self, batch_id: int) -> GateReport: ...


def _margin_text(row: GateRow) -> str:
    margin = row["margin_points"]
    if margin is None:
        return "undefined"
    return f"{margin:+f} points"


def _fields(threshold_text: str | None = None) -> str:
    """Gate fields; a correction form carries the recorded
    threshold so fixing anything else never forces retyping it
    from memory, while the basis choice stays unpreselected and
    the set-a-gate form stays blank."""
    value = f' value="{esc(threshold_text)}"' if threshold_text is not None else ""
    return (
        '<label>Basis <select name="basis" required>'
        '<option value="">choose agreement or completion</option>'
        '<option value="agreement">agreement</option>'
        '<option value="completion">completion</option></select></label> '
        f'<label>Threshold percent <input name="threshold" required{value}></label> '
    )


class QualityGatePagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> GateStore: ...

    def quality_gate_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.quality_gate(batch_id)
        median_margin = report["median_margin_points"]
        median_text = (
            "undefined"
            if median_margin is None
            else f"{format(median_margin, 'f')} percentage points"
        )
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/quality-gate/{row['id']}"
            observed = row["observed_percent"]
            observed_text = (
                "undefined" if observed is None else f"{format(observed, 'f')}%"
            )
            actions, standing = register_row_actions(
                self.form,
                base,
                row["withdrawn"],
                _fields(format(row["threshold_percent"], "f")),
            )
            rows += (
                f"<tr><td>{esc(row['basis'])}</td>"
                f"<td>{format(row['threshold_percent'], 'f')}%</td>"
                f"<td>{observed_text} "
                f"({row['numerator']}/{row['denominator']})</td>"
                f"<td>{_margin_text(row)}</td>"
                f"<td>{esc(row['verdict'])}</td>"
                f"<td>{esc(row['set_by'])}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="8">No quality gate yet. Set one '
                "below with your own threshold.</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Set a batch quality gate for delivery: you choose the
        basis and the threshold percent — nothing is preselected
        and no threshold is invented. Agreement is agreed over
        compared double-labeled tasks; completion is final or
        excluded over non-gold tasks. At the threshold passes; a
        zero denominator is undefined, never a pass. Margin is
        the observed percent minus your threshold, in percentage
        points, and is undefined when the observed percent is.
        This batch verdict is distinct from the per-labeler
        quality bar.
        Standing {report["standing"]}, pass {report["passed"]},
        fail {report["failed"]}, undefined {report["undefined"]},
        withdrawn {report["withdrawn"]} named beside the total.
        The median margin is the middle signed observed-minus-
        threshold value in percentage points over standing gates
        with a defined observed percent (mean of the two middle
        values for an even count, NIST/SEMATECH e-Handbook
        1.3.5.1); withdrawn and undefined gates stay out, and with
        none defined it is undefined, never 0:
        median margin {median_text}.</p>
        <p><a href="/batch/{batch_id}/quality-gate.csv">Download
        this gate as CSV</a> ·
        <a href="/batch/{batch_id}/quality-gate/print">Printable
        quality gate sheet</a>, the
        <a href="/quality-gate/decisions/print">Printable quality
        gate decisions</a> register, or its
        <a href="/quality-gate/decisions.csv">decisions CSV</a>.</p>
        <table><tr><th>Basis</th><th>Threshold</th><th>Observed</th>
        <th>Margin</th><th>Verdict</th><th>Set by</th><th>Standing</th>
        <th>Correct / withdraw / restore</th></tr>{rows}</table>
        <h2>Set quality gate</h2>
        {
            self.form(
                f"/batch/{batch_id}/quality-gate",
                _fields() + '<label>Recorded by <input name="actor" required></label>',
                "Set quality gate",
            )
        }
        """
        return self.page(f"Quality gate — {batch['name']}", body, message, error)

    def quality_gate_print_page(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.quality_gate(batch_id)
        median_margin = report["median_margin_points"]
        median_text = (
            "undefined" if median_margin is None else format(median_margin, "f")
        )
        rows = ""
        for row in report["rows"]:
            observed = row["observed_percent"]
            observed_text = (
                "undefined" if observed is None else f"{format(observed, 'f')}%"
            )
            standing = "withdrawn" if row["withdrawn"] else "standing"
            rows += (
                f"<tr><td>{esc(row['basis'])}</td>"
                f"<td>{format(row['threshold_percent'], 'f')}%</td>"
                f"<td>{observed_text} "
                f"({row['numerator']}/{row['denominator']})</td>"
                f"<td>{_margin_text(row)}</td>"
                f"<td>{esc(row['verdict'])}</td>"
                f"<td>{esc(row['set_by'])}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="7">No quality gate yet. Set one '
                "on the quality gate screen with your own threshold."
                "</td></tr>"
            )
        body = (
            print_head(
                f"Quality gate sheet: {esc(batch['name'])}",
                "56rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/quality-gate">Back to
quality gate</a> <a href="/batch/{batch_id}/quality-gate.csv">Quality
gate (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Quality gate sheet: {esc(batch["name"])}</h1>
<p>The leader chose each basis and threshold percent — nothing is
preselected and no threshold is invented. Agreement is agreed over
compared double-labeled tasks; completion is final or excluded over
non-gold tasks. At the threshold passes; a zero denominator is
undefined, never a pass. Margin is the observed percent minus
the threshold, in percentage points, and is undefined when the
observed percent is. Withdrawn gates stay named below and stay
out of every count. The median margin is the middle signed
observed-minus-threshold value in percentage points over standing
gates with a defined observed percent (mean of the two middle
values for an even count, NIST/SEMATECH e-Handbook 1.3.5.1);
undefined gates stay out, and with none defined it is undefined,
never 0.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Standing gates</td><td>{report["standing"]}</td></tr>
<tr><td>Pass</td><td>{report["passed"]}</td></tr>
<tr><td>Fail</td><td>{report["failed"]}</td></tr>
<tr><td>Undefined</td><td>{report["undefined"]}</td></tr>
<tr><td>Withdrawn</td><td>{report["withdrawn"]}</td></tr>
<tr><td>Median margin (percentage points)</td>
<td>{median_text}</td></tr>
</table>
<h2>Quality gates</h2>
<table><tr><th>Basis</th><th>Threshold</th><th>Observed</th>
<th>Margin</th><th>Verdict</th><th>Set by</th><th>Standing</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
