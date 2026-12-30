"""Gold known-answer screen: the lead's view, never the labeler's."""

from ..gold_print import median_labeler_score
from ..number_text import exact_decimal_text
from ..store_gold_reports import GoldScoreRow
from .common import PagesShellContract, esc
from .gold_reports import GoldReportsPagesMixin
from .gold_reports import GoldStore as GoldStore
from .print_style import PRINT_SIGN_FOOTER, print_head


class GoldPagesMixin(GoldReportsPagesMixin, PagesShellContract):
    @staticmethod
    def _median_labeler_score_text(scores: list[GoldScoreRow]) -> str:
        median = median_labeler_score(scores)
        return (
            "undefined" if median is None else exact_decimal_text(median * 100, 1) + "%"
        )

    def gold_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        scores = self.store.gold_scores(batch_id)
        score_rows = "".join(
            f"<tr><td>{esc(s['labeler_name'])}</td>"
            f"<td>{s['assigned']}</td><td>{s['answered']}</td>"
            f"<td>{s['correct']}/{s['answered']}</td>"
            f"<td>{'' if s['score'] is None else format(s['score'] * 100, '.1f') + '%'}"
            f"{'undefined (nothing answered yet)' if s['score'] is None else ''}"
            "</td></tr>"
            for s in scores
        ) or ('<tr><td colspan="5">No gold tasks assigned yet.</td></tr>')
        gold = self.store.list_gold(batch_id)
        gold_rows = ""
        for g in gold:
            if g["status"] == "active":
                action = self.form(
                    f"/batch/{batch_id}/gold/{g['item_id']}/withdraw",
                    '<label>Withdrawn by <input name="actor" required></label> '
                    '<label>Why <input name="reason" required></label>',
                    "Withdraw",
                )
            else:
                action = self.form(
                    f"/batch/{batch_id}/gold/{g['item_id']}/restore",
                    '<label>Restored by <input name="actor" required></label> '
                    '<label>Why <input name="reason" required></label>',
                    "Restore",
                )
            gold_rows += (
                f"<tr><td>{esc(g['external_id'])}</td>"
                f'<td dir="auto">{esc(g["text"])}</td>'
                f"<td>{esc(g['expected_label'])}</td>"
                f"<td>{esc(g['status'])}</td>"
                f"<td>{g['correct']}/{g['answered']} of {g['assigned']}</td>"
                f"<td>{action}</td></tr>"
            )
        if not gold_rows:
            gold_rows = '<tr><td colspan="6">No gold tasks yet.</td></tr>'
        label_options = "".join(
            f'<option value="{esc(label)}">{esc(label)}</option>'
            for label in batch["label_set"]
        )
        checkboxes = "".join(
            f'<label><input type="checkbox" name="labeler_id" '
            f'value="{esc(entry["id"])}"> {esc(entry["name"])}</label> '
            for entry in self.store.list_labelers()
        )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Known-answer tasks mixed into this batch. Labelers see them
        in their queue like any other task, with no mark and no
        expected answer. Gold never enters agreement, quality or
        delivery counts. The score is correct / answered over active
        gold tasks; the program sets no pass bar.</p>
        <h2>Gold score per labeler</h2>
        <table><tr><th>Labeler</th><th>Assigned</th><th>Answered</th>
        <th>Correct</th><th>Score</th></tr>{score_rows}</table>
        <p>Median labeler gold score {self._median_labeler_score_text(scores)}:
        the middle correct / answered score over the labelers who
        answered (mean of the two middle scores for an even count),
        each labeler weighted equally, after the NIST/SEMATECH
        e-Handbook of Statistical Methods, 1.3.5.1 Measures of
        Location. A labeler who answered nothing stays out, with
        nobody answered it is undefined, never 0, and no pass bar
        is set for you.</p>
        <p><a href="/batch/{batch_id}/gold.csv">Download gold scores (CSV)</a>
        · <a href="/batch/{batch_id}/gold-difficulty">Gold item
        difficulty</a>: which gold task labelers miss most.
        · <a href="/batch/{batch_id}/gold-coverage">Gold coverage
        per label</a>: which labels the gold set never tests.
        · <a href="/batch/{batch_id}/gold-print">Printable gold
        report</a>: scores, hardest tasks and coverage on one
        clean page to print or file, with a combined CSV.</p>
        <h2>Gold tasks</h2>
        <p><a href="/batch/{batch_id}/gold-tasks/print">Printable
        gold tasks register</a> ·
        <a href="/batch/{batch_id}/gold-tasks.csv">Gold tasks
        (CSV)</a>: every gold task below, withdrawn ones named. ·
        <a href="/all-gold-tasks/print">Printable gold tasks
        across batches</a> ·
        <a href="/all-gold-tasks.csv">Gold tasks across batches
        (CSV)</a>: every gold task in every batch. ·
        <a href="/batch/{batch_id}/restored-gold/print">Printable
        restored gold tasks</a> ·
        <a href="/batch/{batch_id}/restored-gold.csv">Restored gold
        tasks (CSV)</a>: every gold task restored after withdrawal,
        newest first. ·
        <a href="/batch/{batch_id}/gold-events/print">Printable
        gold events register</a> ·
        <a href="/batch/{batch_id}/gold-events.csv">Gold events
        (CSV)</a>: every gold decision as recorded.</p>
        <table><tr><th>Id</th><th>Text</th><th>Expected</th><th>Status</th>
        <th>Correct/answered of assigned</th><th></th></tr>{gold_rows}</table>
        <h2>Add one gold task</h2>
        {
            self.form(
                f"/batch/{batch_id}/gold/add",
                '<label>Task id <input name="external_id" required></label> '
                '<label>Text <input name="text" required></label> '
                f'<label>Expected label <select name="expected_label">'
                f"{label_options}</select></label> "
                '<label>Recorded by <input name="actor" required></label>',
                "Add gold task",
            )
        }
        <h2>Import gold tasks (CSV)</h2>
        <p>Header <code>external_id,text,expected_label</code>. Any wrong
        line refuses the whole file and names every line; nothing is
        imported from a partly wrong file.</p>
        <form method="post" action="/batch/{batch_id}/gold/import"
        enctype="multipart/form-data">{self.csrf_field()}
        <p><input type="file" name="gold_file" required></p>
        <p><label>Recorded by <input name="actor" required></label></p>
        <p><button type="submit">Import gold tasks</button></p></form>
        <h2>Assign gold tasks</h2>
        <p>Every active gold task goes to each chosen labeler;
        assignments already present are kept.</p>
        {
            self.form(
                f"/batch/{batch_id}/gold/assign",
                f"<p>{checkboxes}</p>"
                '<label>Recorded by <input name="actor" required></label>',
                "Assign gold tasks",
            )
        }
        """
        return self.page(f"Gold tasks: {batch['name']}", body, message, error)

    def gold_print_page(self, batch_id: int) -> bytes | None:
        """The gold report as a clean printed page: summary,
        per-labeler scores, hardest tasks and coverage per label,
        reading the same results the gold screens show. No
        editing controls or navigation; withdrawn gold stays out
        of every count and is counted beside the summary."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        scores = self.store.gold_scores(batch_id)
        difficulty = self.store.gold_difficulty(batch_id)
        coverage = self.store.gold_coverage(batch_id)

        def rate_text(rate: float | None) -> str:
            if rate is None:
                return "undefined (nothing answered yet)"
            return f"{rate * 100:.1f}%"

        score_rows = (
            "".join(
                f"<tr><td>{esc(s['labeler_name'])}</td>"
                f"<td>{s['assigned']}</td><td>{s['answered']}</td>"
                f"<td>{s['correct']}/{s['answered']}</td>"
                f"<td>{rate_text(s['score'])}</td></tr>"
                for s in scores
            )
            or '<tr><td colspan="5">No gold tasks assigned yet.</td></tr>'
        )
        task_rows = ""
        for row in difficulty["rows"]:
            wrong = (
                ", ".join(
                    f"{esc(a['label'])} ×{a['count']}" for a in row["wrong_answers"]
                )
                or "—"
            )
            task_rows += (
                f"<tr><td>{esc(row['external_id'])}</td>"
                f'<td dir="auto">{esc(row["text"])}</td>'
                f"<td>{esc(row['expected_label'])}</td>"
                f"<td>{row['assigned']}</td><td>{row['answered']}</td>"
                f"<td>{row['correct']}</td><td>{row['wrong']}</td>"
                f"<td>{rate_text(row['rate'])}</td><td>{wrong}</td></tr>"
            )
        if not task_rows:
            task_rows = '<tr><td colspan="9">No gold tasks yet.</td></tr>'
        coverage_rows = ""
        for cov in coverage["rows"]:
            share = (
                "undefined (no active gold tasks)"
                if cov["share"] is None
                else f"{cov['share'] * 100:.1f}%"
            )
            coverage_rows += (
                f"<tr><td>{esc(cov['label'])}</td>"
                f"<td>{'covered' if cov['covered'] else 'uncovered'}</td>"
                f"<td>{cov['active_tasks']}</td>"
                f"<td>{cov['withdrawn_tasks']}</td>"
                f"<td>{share}</td><td>{cov['assigned']}</td>"
                f"<td>{cov['answered']}</td><td>{cov['correct']}</td>"
                f"<td>{cov['wrong']}</td>"
                f"<td>{rate_text(cov['rate'])}</td></tr>"
            )
        if not coverage_rows:
            coverage_rows = '<tr><td colspan="10">This batch has no labels.</td></tr>'
        coverage_rate = (
            "undefined"
            if coverage["coverage_rate"] is None
            else f"{coverage['coverage_rate'] * 100:.1f}%"
        )
        labels_covered_text = (
            f"{coverage['labels_covered']} of {coverage['labels_total']} "
            f"({coverage_rate})"
        )
        labels_covered_text = (
            f"{coverage['labels_covered']} of {coverage['labels_total']} "
            f"({coverage_rate})"
        )
        uncovered = (
            ", ".join(esc(label) for label in coverage["uncovered_labels"])
            or "none — every label has active gold"
        )
        empty_note = (
            "<p>No gold tasks yet in this batch, so every rate below "
            "is undefined rather than 0.</p>"
            if not coverage["active_tasks"] and not coverage["withdrawn_tasks"]
            else ""
        )
        body = (
            print_head(f"Gold report: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/gold">Back to gold
tasks</a> <a href="/batch/{batch_id}/gold-print.csv">Gold report
(CSV)</a> Use your browser's print command for a paper or PDF
copy; this line does not print.</p>
<h1>Gold report: {esc(batch["name"])}</h1>
<p>Known-answer tasks mixed into this batch. Scores are correct /
answered over active gold tasks; withdrawn gold tasks stay out of
every count. The program sets no pass bar and no minimum gold
per label — what these numbers mean is the QA lead's call. The
median labeler gold score is the middle correct / answered score
over the labelers who answered (mean of the two middle scores
for an even count), each labeler weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; a labeler who answered nothing stays out
and with nobody answered it is undefined, never 0.</p>
{empty_note}
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Active gold tasks</td><td>{coverage["active_tasks"]}</td></tr>
<tr><td>Withdrawn gold tasks</td><td>{coverage["withdrawn_tasks"]}</td></tr>
<tr><td>Answers on active gold tasks</td>
<td>{coverage["correct"]} correct of {coverage["answered"]} answered</td></tr>
<tr><td>Overall correct rate</td>
<td>{rate_text(coverage["overall_rate"])}</td></tr>
<tr><td>Median labeler gold score</td>
<td>{self._median_labeler_score_text(scores)}</td></tr>
<tr><td>Labels covered</td><td>{labels_covered_text}</td></tr>
<tr><td>Uncovered labels</td><td>{uncovered}</td></tr>
</table>
<h2>Gold score per labeler</h2>
<table><tr><th>Labeler</th><th>Assigned</th><th>Answered</th>
<th>Correct</th><th>Score</th></tr>{score_rows}</table>
<h2>Gold tasks, hardest first</h2>
<table><tr><th>Id</th><th>Text</th><th>Expected</th>
<th>Assigned</th><th>Answered</th><th>Correct</th><th>Wrong</th>
<th>Correct rate</th><th>Wrong answers given</th></tr>{task_rows}</table>
<h2>Gold coverage per label, gaps first</h2>
<table><tr><th>Label</th><th>Coverage</th>
<th>Active gold tasks</th><th>Withdrawn</th><th>Share</th>
<th>Assigned</th><th>Answered</th><th>Correct</th>
<th>Wrong</th><th>Correct rate</th></tr>{coverage_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
