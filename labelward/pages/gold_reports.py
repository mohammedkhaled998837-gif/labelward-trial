"""Gold difficulty and coverage screens with print views."""

from typing import TYPE_CHECKING, Protocol

from ..gold_coverage import GoldCoverageReport
from ..gold_difficulty import GoldDifficultyReport
from ..store_batches_labelers import LabelerRow
from ..store_batches_types import BatchRow
from ..store_gold import GoldRow, GoldScoreRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class GoldStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_gold(self, batch_id: int) -> list[GoldRow]: ...

    def gold_scores(self, batch_id: int) -> list[GoldScoreRow]: ...

    def gold_difficulty(self, batch_id: int) -> GoldDifficultyReport: ...

    def gold_coverage(self, batch_id: int) -> GoldCoverageReport: ...

    def list_labelers(self) -> list[LabelerRow]: ...


class GoldReportsPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> GoldStore: ...

    def gold_difficulty_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.gold_difficulty(batch_id)
        rows = ""
        for row in report["rows"]:
            rate = (
                "undefined (nothing answered yet)"
                if row["rate"] is None
                else f"{row['rate'] * 100:.1f}%"
            )
            wrong = (
                ", ".join(
                    f"{esc(a['label'])} ×{a['count']}" for a in row["wrong_answers"]
                )
                or "—"
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f'<td dir="auto">{esc(row["text"])}</td>'
                f"<td>{esc(row['expected_label'])}</td>"
                f"<td>{row['assigned']}</td><td>{row['answered']}</td>"
                f"<td>{row['correct']}</td><td>{row['wrong']}</td>"
                f"<td>{rate}</td><td>{wrong}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="9">No active gold tasks yet.</td></tr>'
        overall = (
            "undefined (nothing answered yet)"
            if report["overall_rate"] is None
            else f"{report['overall_rate'] * 100:.1f}%"
        )
        median = (
            "undefined (nothing answered yet)"
            if report["median_task_rate"] is None
            else f"{report['median_task_rate'] * 100:.1f}%"
        )
        median_answered = (
            "undefined (no active gold tasks)"
            if report["median_answered_per_active_task"] is None
            else f"{report['median_answered_per_active_task']:.2f}"
        )
        body = f"""
        <p><a href="/batch/{batch_id}/gold">Back to gold tasks</a></p>
        <p>How hard each active gold task proved, hardest first: the
        correct rate is correct / answered over the same current
        answers the per-labeler gold score reads. A task nobody
        answered has no rate — undefined, never 0 — and lists after
        every answered task. Withdrawn gold tasks stay out of this
        ranking. The wrong answers given sit beside each task, so a
        task everyone misses the same way stands out; whether that
        means a hard task or a wrong expected answer is your call —
        the program sets no difficulty band. The median gold-task
        correct rate weights every answered task equally, beside the
        overall rate that weights every answer equally. The median
        answered per active gold task is the middle answered count
        over every active task, unanswered tasks included at a real
        0 and withdrawn tasks out (mean of the two middle counts
        for an even number of active tasks), after the
        NIST/SEMATECH e-Handbook of Statistical Methods, section
        1.3.5.1; no typical answer-count target is set.</p>
        <table><tr><th>Measure</th><th>Value</th></tr>
        <tr><td>Active gold tasks</td><td>{report["active_tasks"]}</td></tr>
        <tr><td>Answered at least once</td>
        <td>{report["answered_tasks"]}</td></tr>
        <tr><td>Not answered yet</td>
        <td>{report["unanswered_tasks"]}</td></tr>
        <tr><td>Withdrawn (out of the ranking)</td>
        <td>{report["withdrawn_tasks"]}</td></tr>
        <tr><td>Answers on active gold tasks</td>
        <td>{report["correct"]} correct of {report["answered"]} answered</td></tr>
        <tr><td>Overall correct rate</td><td>{overall}</td></tr>
        <tr><td>Median gold-task correct rate</td><td>{median}</td></tr>
        <tr><td>Median answered per active gold task</td>
        <td>{median_answered}</td></tr>
        </table>
        <h2>Gold tasks, hardest first</h2>
        <table><tr><th>Id</th><th>Text</th><th>Expected</th>
        <th>Assigned</th><th>Answered</th><th>Correct</th><th>Wrong</th>
        <th>Correct rate</th><th>Wrong answers given</th></tr>{rows}</table>
        <p><a href="/batch/{batch_id}/gold-difficulty.csv">Download
        gold difficulty (CSV)</a>, or open the
        <a href="/batch/{batch_id}/gold-difficulty/print">Printable
        gold difficulty</a> sheet.</p>
        """
        return self.page(f"Gold item difficulty: {batch['name']}", body, message, error)

    def gold_difficulty_print_page(self, batch_id: int) -> bytes | None:
        """The gold difficulty ranking as a clean printed sheet:
        same report as the screen and CSV, hardest first, no form."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.gold_difficulty(batch_id)
        rows = ""
        for row in report["rows"]:
            rate = (
                "undefined (nothing answered yet)"
                if row["rate"] is None
                else f"{row['rate'] * 100:.1f}%"
            )
            wrong = (
                ", ".join(
                    f"{esc(a['label'])} ×{a['count']}" for a in row["wrong_answers"]
                )
                or "—"
            )
            rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f'<td dir="auto">{esc(row["text"])}</td>'
                f"<td>{esc(row['expected_label'])}</td>"
                f"<td>{row['assigned']}</td><td>{row['answered']}</td>"
                f"<td>{row['correct']}</td><td>{row['wrong']}</td>"
                f"<td>{rate}</td><td>{wrong}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="9">No active gold tasks yet.</td></tr>'
        overall = (
            "undefined (nothing answered yet)"
            if report["overall_rate"] is None
            else f"{report['overall_rate'] * 100:.1f}%"
        )
        median = (
            "undefined (nothing answered yet)"
            if report["median_task_rate"] is None
            else f"{report['median_task_rate'] * 100:.1f}%"
        )
        median_answered = (
            "undefined (no active gold tasks)"
            if report["median_answered_per_active_task"] is None
            else f"{report['median_answered_per_active_task']:.2f}"
        )
        body = (
            print_head(f"Gold difficulty — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/gold-difficulty">
Back to gold difficulty</a>
<a href="/batch/{batch_id}/gold-difficulty.csv">
Download gold difficulty (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold difficulty — {esc(batch["name"])}</h1>
<p>How hard each active gold task proved, hardest first. A task
nobody answered has no rate — undefined, never 0 — and lists after
every answered task. Withdrawn gold tasks stay out of the ranking
and are counted beside it. The program sets no difficulty band.
The median gold-task correct rate weights every answered task
equally, beside the overall rate that weights every answer
equally. The median answered per active gold task is the middle
answered count over every active task, unanswered tasks included
at a real 0 and withdrawn tasks out (mean of the two middle
counts for an even number of active tasks), after the
NIST/SEMATECH e-Handbook of Statistical Methods, section
1.3.5.1; no typical answer-count target is set.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Active gold tasks</td><td>{report["active_tasks"]}</td></tr>
<tr><td>Answered at least once</td>
<td>{report["answered_tasks"]}</td></tr>
<tr><td>Not answered yet</td>
<td>{report["unanswered_tasks"]}</td></tr>
<tr><td>Withdrawn (out of the ranking)</td>
<td>{report["withdrawn_tasks"]}</td></tr>
<tr><td>Answers on active gold tasks</td>
<td>{report["correct"]} correct of {report["answered"]} answered</td></tr>
<tr><td>Overall correct rate</td><td>{overall}</td></tr>
<tr><td>Median gold-task correct rate</td><td>{median}</td></tr>
<tr><td>Median answered per active gold task</td>
<td>{median_answered}</td></tr>
</table>
<h2>Gold tasks, hardest first</h2>
<table><tr><th>Id</th><th>Text</th><th>Expected</th>
<th>Assigned</th><th>Answered</th><th>Correct</th><th>Wrong</th>
<th>Correct rate</th><th>Wrong answers given</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def gold_coverage_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.gold_coverage(batch_id)
        rows = ""
        for row in report["rows"]:
            share = (
                "undefined (no active gold tasks)"
                if row["share"] is None
                else f"{row['share'] * 100:.1f}%"
            )
            rate = (
                "undefined (nothing answered yet)"
                if row["rate"] is None
                else f"{row['rate'] * 100:.1f}%"
            )
            rows += (
                f"<tr><td>{esc(row['label'])}</td>"
                f"<td>{'covered' if row['covered'] else 'uncovered'}</td>"
                f"<td>{row['active_tasks']}</td>"
                f"<td>{row['withdrawn_tasks']}</td>"
                f"<td>{share}</td><td>{row['assigned']}</td>"
                f"<td>{row['answered']}</td><td>{row['correct']}</td>"
                f"<td>{row['wrong']}</td><td>{rate}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="10">This batch has no labels.</td></tr>'
        coverage = (
            "undefined"
            if report["coverage_rate"] is None
            else f"{report['coverage_rate'] * 100:.1f}%"
        )
        overall = (
            "undefined (nothing answered yet)"
            if report["overall_rate"] is None
            else f"{report['overall_rate'] * 100:.1f}%"
        )
        uncovered = (
            ", ".join(esc(label) for label in report["uncovered_labels"])
            or "none — every label has active gold"
        )
        median_active = (
            "undefined (no labels)"
            if report["median_active_tasks"] is None
            else f"{report['median_active_tasks']:.2f}"
        )
        body = f"""
        <p><a href="/batch/{batch_id}/gold">Back to gold tasks</a></p>
        <p>Whether the gold set tests every label in this batch. A
        label with no active gold task is never checked by gold,
        however good a labeler's gold score looks, so uncovered
        labels are named first and the least-covered follow.
        Withdrawn gold tasks are counted beside their label and
        their answers stay out of the counts, as in the gold
        score; withdrawing the last gold task of a label uncovers
        it until the task is restored on the gold page. The share
        is the label's active gold tasks over all active gold
        tasks, and the correct rate is correct / answered over
        the same current answers the gold score reads. The
        program sets no minimum gold per label — how much is
        enough is your call. The median active gold tasks per
        label is the middle count over the whole label set,
        uncovered labels included at zero (mean of the two
        middle counts for an even number of labels), after the
        NIST/SEMATECH e-Handbook of Statistical Methods,
        section 1.3.5.1.</p>
        <table><tr><th>Measure</th><th>Value</th></tr>
        <tr><td>Labels covered</td>
        <td>{report["labels_covered"]} of {report["labels_total"]}
        ({coverage})</td></tr>
        <tr><td>Median active gold tasks per label</td>
        <td>{median_active}</td></tr>
        <tr><td>Uncovered labels</td><td>{uncovered}</td></tr>
        <tr><td>Active gold tasks</td><td>{report["active_tasks"]}</td></tr>
        <tr><td>Withdrawn gold tasks</td>
        <td>{report["withdrawn_tasks"]}</td></tr>
        <tr><td>Answers on active gold tasks</td>
        <td>{report["correct"]} correct of {report["answered"]} answered</td></tr>
        <tr><td>Overall correct rate</td><td>{overall}</td></tr>
        </table>
        <h2>Gold coverage per label, gaps first</h2>
        <table><tr><th>Label</th><th>Coverage</th>
        <th>Active gold tasks</th><th>Withdrawn</th><th>Share</th>
        <th>Assigned</th><th>Answered</th><th>Correct</th>
        <th>Wrong</th><th>Correct rate</th></tr>{rows}</table>
        <p><a href="/batch/{batch_id}/gold-coverage.csv">Download
        gold coverage (CSV)</a>, or open the
        <a href="/batch/{batch_id}/gold-coverage/print">Printable
        gold coverage</a> sheet.</p>
        """
        return self.page(
            f"Gold coverage per label: {batch['name']}", body, message, error
        )

    def gold_coverage_print_page(self, batch_id: int) -> bytes | None:
        """The gold coverage report as a clean printed sheet: same
        report as the screen and CSV, gaps first, no form."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.gold_coverage(batch_id)
        rows = ""
        for row in report["rows"]:
            share = (
                "undefined (no active gold tasks)"
                if row["share"] is None
                else f"{row['share'] * 100:.1f}%"
            )
            rate = (
                "undefined (nothing answered yet)"
                if row["rate"] is None
                else f"{row['rate'] * 100:.1f}%"
            )
            rows += (
                f"<tr><td>{esc(row['label'])}</td>"
                f"<td>{'covered' if row['covered'] else 'uncovered'}</td>"
                f"<td>{row['active_tasks']}</td>"
                f"<td>{row['withdrawn_tasks']}</td>"
                f"<td>{share}</td><td>{row['assigned']}</td>"
                f"<td>{row['answered']}</td><td>{row['correct']}</td>"
                f"<td>{row['wrong']}</td><td>{rate}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="10">This batch has no labels.</td></tr>'
        coverage = (
            "undefined"
            if report["coverage_rate"] is None
            else f"{report['coverage_rate'] * 100:.1f}%"
        )
        overall = (
            "undefined (nothing answered yet)"
            if report["overall_rate"] is None
            else f"{report['overall_rate'] * 100:.1f}%"
        )
        uncovered = (
            ", ".join(esc(label) for label in report["uncovered_labels"])
            or "none — every label has active gold"
        )
        median_active = (
            "undefined (no labels)"
            if report["median_active_tasks"] is None
            else f"{report['median_active_tasks']:.2f}"
        )
        body = (
            print_head(f"Gold coverage — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/gold-coverage">
Back to gold coverage</a>
<a href="/batch/{batch_id}/gold-coverage.csv">
Download gold coverage (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold coverage — {esc(batch["name"])}</h1>
<p>A label with no active gold task is never checked by gold, so
uncovered labels are named first. Withdrawn gold tasks are counted
beside their label and their answers stay out of the counts. The
program sets no minimum gold per label. The median active
gold tasks per label is the middle count over the whole label
set, uncovered labels included at zero, after the
NIST/SEMATECH e-Handbook of Statistical Methods, section
1.3.5.1.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Labels covered</td>
<td>{report["labels_covered"]} of {report["labels_total"]}
({coverage})</td></tr>
<tr><td>Median active gold tasks per label</td>
<td>{median_active}</td></tr>
<tr><td>Uncovered labels</td><td>{uncovered}</td></tr>
<tr><td>Active gold tasks</td><td>{report["active_tasks"]}</td></tr>
<tr><td>Withdrawn gold tasks</td>
<td>{report["withdrawn_tasks"]}</td></tr>
<tr><td>Answers on active gold tasks</td>
<td>{report["correct"]} correct of {report["answered"]} answered</td></tr>
<tr><td>Overall correct rate</td><td>{overall}</td></tr>
</table>
<h2>Gold coverage per label, gaps first</h2>
<table><tr><th>Label</th><th>Coverage</th>
<th>Active gold tasks</th><th>Withdrawn</th><th>Share</th>
<th>Assigned</th><th>Answered</th><th>Correct</th>
<th>Wrong</th><th>Correct rate</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
