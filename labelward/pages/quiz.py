"""Guideline quiz screen: questions, pass mark, attempts per labeler."""

import io
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_of_fractions
from ..store_batches_labelers import LabelerRow
from ..store_common import _csv_cell
from ..store_quiz import QuizRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import register_reason_form


class QuizStore(Protocol):
    """The store surface the quiz pages use."""

    def list_quizzes(self) -> list[QuizRow]: ...

    def get_quiz(self, quiz_id: int) -> QuizRow | None: ...

    def list_labelers(self) -> list[LabelerRow]: ...


def _median_best_percent(quiz: QuizRow) -> Decimal | None:
    """Median of each attempted labeler's best standing percent:
    the middle value after sorting, or the mean of the two middle
    values for an even count (NIST/SEMATECH e-Handbook 1.3.5.1).
    Nobody attempted means undefined, never zero."""
    median = median_of_fractions(
        Fraction(Decimal(row["best_percent"])) for row in quiz["summary"]
    )
    if median is None:
        return None
    return (Decimal(median.numerator) / Decimal(median.denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _median_best_text(quiz: QuizRow) -> str:
    median = _median_best_percent(quiz)
    return "undefined" if median is None else f"{median}%"


class QuizPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> QuizStore: ...

    def quiz_page(self, message: str | None = None, error: str | None = None) -> bytes:
        rows = ""
        for quiz in self.store.list_quizzes():
            standing = (
                f"withdrawn: {esc(quiz['withdraw_reason'])}"
                if quiz["withdrawn_at"]
                else "standing"
            )
            passed = sum(1 for row in quiz["summary"] if row["latest_result"] == "pass")
            rows += (
                f'<tr><td><a href="/quiz/{quiz["id"]}">'
                f"{esc(quiz['title'])}</a></td>"
                f"<td>{esc(quiz['pass_mark_percent'])}%</td>"
                f"<td>{len(quiz['questions'])}</td>"
                f"<td>{len(quiz['summary'])}</td><td>{passed}</td>"
                f"<td>{_median_best_text(quiz)}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="7">No guideline quizzes yet.</td></tr>'
        body = f"""
        <p>Check each labeler read the guidelines before work. You
        write the questions, the expected answers, and the pass mark
        percent — nothing is preselected. An answer counts correct
        when it equals the expected answer after trimming and
        ignoring letter case. Median best is the median of each
        attempted labeler's best standing percent — the middle
        value after sorting, or the mean of the two middle values
        (NIST/SEMATECH e-Handbook 1.3.5.1); nobody attempted means
        undefined, not zero.</p>
        <p><a href="/quiz/print">Printable guideline quizzes</a>,
        or <a href="/quiz.csv">Download guideline quizzes as
        CSV</a>. Every creation, attempt, withdrawal, and restore
        stays on the <a href="/quiz/decisions/print">Printable quiz
        decisions</a> register, or download it as
        <a href="/quiz/decisions.csv">quiz decisions CSV</a>.</p>
        <table><tr><th>Quiz</th><th>Pass mark</th><th>Questions</th>
        <th>Labelers attempted</th><th>Latest attempt passed</th>
        <th>Median best</th><th>Standing</th></tr>{rows}</table>
        <h2>New guideline quiz</h2>
        {
            self.form(
                "/quiz",
                '<label>Title <input name="title" required></label> '
                "<label>Pass mark (percent, as you set it) "
                '<input name="pass_mark_percent" required></label> '
                '<label>Created by <input name="created_by" required></label>',
                "Create quiz",
            )
        }
        """
        return self.page("Guideline quiz", body, message, error)

    def quiz_detail_page(
        self,
        quiz_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        quiz = self.store.get_quiz(quiz_id)
        if quiz is None:
            return None
        question_rows = ""
        answer_fields = ""
        for number, question in enumerate(quiz["questions"], start=1):
            if question["withdrawn_at"]:
                standing = f"withdrawn: {esc(question['withdraw_reason'])}"
                actions = register_reason_form(
                    self.form,
                    f"/quiz/{quiz_id}/questions/{question['id']}/restore",
                    "restore",
                    "Restore question",
                )
            else:
                standing = "standing"
                actions = register_reason_form(
                    self.form,
                    f"/quiz/{quiz_id}/questions/{question['id']}/withdraw",
                    "withdraw",
                    "Withdraw question",
                )
                answer_fields += (
                    f"<label>{number}. {esc(question['prompt'])} "
                    f'<input name="answer_{question["id"]}" required>'
                    "</label><br>"
                )
            question_rows += (
                f"<tr><td>{number}</td><td>{esc(question['prompt'])}</td>"
                f"<td>{esc(question['expected_answer'])}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not question_rows:
            question_rows = '<tr><td colspan="5">No questions yet.</td></tr>'
        summary_rows = (
            "".join(
                f"<tr><td>{esc(row['labeler_name'])}</td>"
                f"<td>{row['attempts']}</td><td>{row['best_percent']}%</td>"
                f"<td>{esc(row['latest_result'])}</td></tr>"
                for row in quiz["summary"]
            )
            or '<tr><td colspan="4">No attempts yet.</td></tr>'
        )
        attempt_rows = ""
        for attempt in quiz["attempts"]:
            if attempt["withdrawn_at"]:
                standing = f"withdrawn: {esc(attempt['withdraw_reason'])}"
                actions = register_reason_form(
                    self.form,
                    f"/quiz/{quiz_id}/attempts/{attempt['id']}/restore",
                    "restore",
                    "Restore attempt",
                )
            else:
                standing = "standing"
                actions = register_reason_form(
                    self.form,
                    f"/quiz/{quiz_id}/attempts/{attempt['id']}/withdraw",
                    "withdraw",
                    "Withdraw attempt",
                )
            attempt_rows += (
                f"<tr><td>{attempt['id']}</td>"
                f"<td>{esc(attempt['labeler_name'])}</td>"
                f"<td>{attempt['correct']}/{attempt['total']}</td>"
                f"<td>{attempt['percent']}%</td>"
                f"<td>{esc(attempt['pass_mark_percent'])}%</td>"
                f"<td>{esc(attempt['result'])}</td>"
                f"<td>{esc(attempt['created_at'])}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not attempt_rows:
            attempt_rows = '<tr><td colspan="9">No attempts yet.</td></tr>'
        labeler_options = "".join(
            f'<option value="{row["id"]}">{esc(row["name"])}</option>'
            for row in self.store.list_labelers()
        )
        if quiz["withdrawn_at"]:
            quiz_actions = register_reason_form(
                self.form, f"/quiz/{quiz_id}/restore", "restore", "Restore quiz"
            )
            standing_note = (
                f"<p class='warn'>Withdrawn: "
                f"{esc(quiz['withdraw_reason'])} — new questions and "
                "attempts are refused until it is restored.</p>"
            )
        else:
            quiz_actions = register_reason_form(
                self.form, f"/quiz/{quiz_id}/withdraw", "withdraw", "Withdraw quiz"
            )
            standing_note = ""
        body = f"""
        <p>Pass mark {esc(quiz["pass_mark_percent"])}%, set by
        {esc(quiz["created_by"])}. An answer counts correct when it
        equals the expected answer after trimming and ignoring letter
        case. The pass mark is recorded on each attempt, so this
        quiz never re-judges an old attempt. Median best across
        attempted labelers: {_median_best_text(quiz)} (the middle
        best percent after sorting, or the mean of the two middle
        values; undefined when nobody has a standing attempt).
        <a href="/quiz/{quiz_id}.csv">Attempts CSV</a>, or open the
        <a href="/quiz/{quiz_id}/print">Printable guideline quiz sheet</a>.</p>
        {standing_note}
        <p>Median attempt percent: {
            f"{quiz['median_attempt_percent']}%"
            if quiz["median_attempt_percent"] is not None
            else "undefined"
        } — the middle percent of the standing attempts, or the
        mean of the two middle percents for an even count (median
        after the NIST/SEMATECH e-Handbook of Statistical Methods
        1.3.5.1). Withdrawn attempts stay outside it, and with no
        standing attempt it is undefined, never 0.</p>
        <h2>Per labeler</h2>
        <table><tr><th>Labeler</th><th>Standing attempts</th>
        <th>Best</th><th>Latest result</th></tr>{summary_rows}</table>
        <h2>Questions</h2>
        <table><tr><th>#</th><th>Prompt</th><th>Expected answer</th>
        <th>Standing</th><th></th></tr>{question_rows}</table>
        <h2>Add a question</h2>
        {
            self.form(
                f"/quiz/{quiz_id}/questions",
                '<label>Prompt <input name="prompt" required></label> '
                "<label>Expected answer "
                '<input name="expected_answer" required></label> '
                '<label>Written by <input name="created_by" required></label>',
                "Add question",
            )
        }
        <h2>Record an attempt</h2>
        {
            self.form(
                f"/quiz/{quiz_id}/attempts",
                '<label>Labeler <select name="labeler_id" required>'
                f"{labeler_options}</select></label><br>{answer_fields}"
                '<label>Recorded by <input name="recorded_by" required></label>',
                "Score attempt",
            )
        }
        <h2>Attempts</h2>
        <table><tr><th>#</th><th>Labeler</th><th>Correct</th>
        <th>Percent</th><th>Pass mark</th><th>Result</th>
        <th>Recorded</th><th>Standing</th><th></th></tr>
        {attempt_rows}</table>
        {quiz_actions}
        """
        return self.page(quiz["title"], body, message, error)

    def quiz_print_page(self, quiz_id: int) -> bytes | None:
        """The guideline quiz as a clean printed sheet: the same
        record as the detail screen and Attempts CSV, no form or
        navigation and no expected answers, so the sheet can be
        handed out. Withdrawn questions and attempts are named
        with their reason and stay outside the counts; the latest
        pass share is undefined when nobody has a standing
        attempt."""
        quiz = self.store.get_quiz(quiz_id)
        if quiz is None:
            return None
        summary = quiz["summary"]
        attempted = len(summary)
        passed = sum(1 for row in summary if row["latest_result"] == "pass")
        if attempted:
            share = (Decimal(passed) * 100 / Decimal(attempted)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            share_text = f"{share}%"
        else:
            share_text = "undefined"
        standing_attempts = sum(1 for a in quiz["attempts"] if not a["withdrawn_at"])
        withdrawn_attempts = len(quiz["attempts"]) - standing_attempts
        standing_questions = sum(1 for q in quiz["questions"] if not q["withdrawn_at"])
        withdrawn_questions = len(quiz["questions"]) - standing_questions
        standing = (
            f"Withdrawn: {esc(quiz['withdraw_reason'])}"
            if quiz["withdrawn_at"]
            else "standing"
        )
        summary_rows = (
            "".join(
                f"<tr><td>{esc(row['labeler_name'])}</td>"
                f"<td>{row['attempts']}</td><td>{row['best_percent']}%</td>"
                f"<td>{esc(row['latest_result'])}</td></tr>"
                for row in summary
            )
            or '<tr><td colspan="4">No attempts yet.</td></tr>'
        )
        question_rows = ""
        for number, question in enumerate(quiz["questions"], start=1):
            qstanding = (
                f"withdrawn: {esc(question['withdraw_reason'])}"
                if question["withdrawn_at"]
                else "standing"
            )
            question_rows += (
                f"<tr><td>{number}</td><td>{esc(question['prompt'])}</td>"
                f"<td>{qstanding}</td></tr>"
            )
        if not question_rows:
            question_rows = '<tr><td colspan="3">No questions yet.</td></tr>'
        attempt_rows = ""
        for attempt in quiz["attempts"]:
            astanding = (
                f"withdrawn: {esc(attempt['withdraw_reason'])}"
                if attempt["withdrawn_at"]
                else "standing"
            )
            attempt_rows += (
                f"<tr><td>{attempt['id']}</td>"
                f"<td>{esc(attempt['labeler_name'])}</td>"
                f"<td>{attempt['correct']}/{attempt['total']}</td>"
                f"<td>{attempt['percent']}%</td>"
                f"<td>{esc(attempt['pass_mark_percent'])}%</td>"
                f"<td>{esc(attempt['result'])}</td>"
                f"<td>{esc(attempt['created_at'])}</td>"
                f"<td>{astanding}</td></tr>"
            )
        if not attempt_rows:
            attempt_rows = '<tr><td colspan="8">No attempts yet.</td></tr>'
        body = (
            print_head("Printable guideline quiz sheet", "56rem")
            + f"""<p class="no-print"><a href="/quiz/{quiz_id}">Back to guideline
quiz</a> <a href="/quiz/{quiz_id}.csv">Attempts CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable guideline quiz sheet</h1>
<p>{esc(quiz["title"])}. Pass mark
{esc(quiz["pass_mark_percent"])}%, set by {esc(quiz["created_by"])}.
{standing}. Withdrawn questions and attempts are named and stay
outside the counts. The median attempt percent is the middle
percent of the standing attempts, or the mean of the two middle
percents for an even count (NIST/SEMATECH e-Handbook 1.3.5.1),
undefined with no standing attempt. Answers never print.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Labelers attempted</td><td>{attempted}</td></tr>
<tr><td>Latest attempt passed</td><td>{passed}</td></tr>
<tr><td>Latest pass share</td><td>{share_text}</td></tr>
<tr><td>Median attempt percent</td><td>{
                f"{quiz['median_attempt_percent']}%"
                if quiz["median_attempt_percent"] is not None
                else "undefined"
            }</td></tr>
<tr><td>Median best</td><td>{_median_best_text(quiz)}</td></tr>
<tr><td>Standing attempts</td><td>{standing_attempts}</td></tr>
<tr><td>Withdrawn attempts (outside counts)</td><td>{withdrawn_attempts}</td></tr>
<tr><td>Standing questions</td><td>{standing_questions}</td></tr>
<tr><td>Withdrawn questions (outside counts)</td><td>{withdrawn_questions}</td></tr>
</table>
<h2>Per labeler</h2>
<table><tr><th>Labeler</th><th>Standing attempts</th><th>Best</th>
<th>Latest result</th></tr>{summary_rows}</table>
<h2>Questions</h2>
<table><tr><th>#</th><th>Prompt</th><th>Standing</th></tr>
{question_rows}</table>
<h2>Attempts</h2>
<table><tr><th>#</th><th>Labeler</th><th>Correct</th><th>Percent</th>
<th>Pass mark</th><th>Result</th><th>Recorded</th><th>Standing</th></tr>
{attempt_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def quizzes_print_page(self) -> bytes:
        """The quizzes list as a clean printed sheet: the same
        list_quizzes rows as the screen, no form or navigation and
        no expected answers; a withdrawn quiz prints named with
        its reason, outside the standing count."""
        quizzes = self.store.list_quizzes()
        withdrawn = sum(1 for q in quizzes if q["withdrawn_at"])
        latest_passed = sum(
            1 for q in quizzes for row in q["summary"] if row["latest_result"] == "pass"
        )
        rows = ""
        for quiz in quizzes:
            passed = sum(1 for row in quiz["summary"] if row["latest_result"] == "pass")
            standing = (
                f"withdrawn: {esc(quiz['withdraw_reason'])}"
                if quiz["withdrawn_at"]
                else "standing"
            )
            rows += (
                f"<tr><td>{esc(quiz['title'])}</td>"
                f"<td>{esc(quiz['pass_mark_percent'])}%</td>"
                f"<td>{len(quiz['questions'])}</td>"
                f"<td>{len(quiz['summary'])}</td><td>{passed}</td>"
                f"<td>{_median_best_text(quiz)}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="7">No guideline quizzes yet.</td></tr>'
        body = (
            print_head("Printable guideline quizzes", "56rem")
            + f"""<p class="no-print"><a href="/quiz">Back to guideline quiz</a>
<a href="/quiz.csv">Download guideline quizzes as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable guideline quizzes</h1>
<p>Quizzes {len(quizzes)} · Standing {len(quizzes) - withdrawn} ·
Withdrawn {withdrawn} · Latest passed {latest_passed}. The pass
mark is the percent the leader set on each quiz; latest passed
counts labelers whose latest standing attempt passed. A withdrawn
quiz stays named with its reason, outside the standing count.
Answers never print.</p>
<table><tr><th>Quiz</th><th>Pass mark</th><th>Questions</th>
<th>Labelers attempted</th><th>Latest attempt passed</th>
<th>Median best</th><th>Standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def quizzes_csv(self) -> str:
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "quiz",
                "pass_mark_percent",
                "questions",
                "labelers_attempted",
                "latest_passed",
                "median_best_percent",
                "standing",
                "withdraw_reason",
            ]
        )
        for quiz in self.store.list_quizzes():
            passed = sum(1 for row in quiz["summary"] if row["latest_result"] == "pass")
            writer.writerow(
                [
                    _csv_cell(quiz["title"]),
                    quiz["pass_mark_percent"],
                    len(quiz["questions"]),
                    len(quiz["summary"]),
                    passed,
                    (
                        ""
                        if _median_best_percent(quiz) is None
                        else str(_median_best_percent(quiz))
                    ),
                    "withdrawn" if quiz["withdrawn_at"] else "standing",
                    _csv_cell(quiz["withdraw_reason"] or ""),
                ]
            )
        return out.getvalue()
