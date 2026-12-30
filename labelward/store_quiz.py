"""Guideline quiz per labeler: leader-written questions and pass mark.

The leader writes everything judged: the quiz title, the pass mark
percent, each question, and its expected answer. Nothing is
preselected or defaulted, and a blank is refused by name instead of
filled in. An answer is correct when it equals the expected answer
after trimming and case-folding — that matching rule is stated on
the screen. The pass mark is snapshotted on each attempt, so a
later quiz never re-judges an old attempt. Percent is Decimal.
"""

import re
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    canonical_name,
    identity_key,
    now_iso,
)
from .store_common import required_name as _required
from .store_contract import StoreContract

_PLAIN_PERCENT = re.compile(r"[0-9]+(?:\.[0-9]+)?")


class QuizQuestionRow(TypedDict):
    """One quiz question as the screen shows it."""

    id: int
    quiz_id: int
    prompt: str
    expected_answer: str
    created_by: str
    created_at: str
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None


class QuizAttemptRow(TypedDict):
    """One scored attempt: correct/total, percent, pass or fail."""

    id: int
    quiz_id: int
    labeler_id: int
    labeler_name: str
    correct: int
    total: int
    percent: str
    pass_mark_percent: str
    result: str
    recorded_by: str
    created_at: str
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None


class QuizSummaryRow(TypedDict):
    """One labeler's standing attempts, best, and latest result."""

    labeler_id: int
    labeler_name: str
    attempts: int
    best_percent: str
    latest_result: str


class QuizRow(TypedDict):
    """One quiz with its questions, attempts, and per-labeler summary."""

    id: int
    title: str
    pass_mark_percent: str
    created_by: str
    created_at: str
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None
    questions: list[QuizQuestionRow]
    attempts: list[QuizAttemptRow]
    summary: list[QuizSummaryRow]
    # Median percent of standing attempts (middle value, or the
    # mean of the two middle values for an even count, after the
    # NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1);
    # None when no attempt stands, never 0.
    median_attempt_percent: str | None


def _percent_text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _pass_mark(value: str) -> Decimal:
    text = (value or "").strip(" \t")
    if not text:
        raise StoreError(
            "the pass mark percent is required; type the mark the "
            "leader set; nothing was saved"
        )
    if not _PLAIN_PERCENT.fullmatch(text):
        raise StoreError(
            f"the pass mark percent must be a plain percent like 75, "
            f"got {value!r}; nothing was saved"
        )
    mark = Decimal(text)
    if mark > 100:
        raise StoreError(
            f"the pass mark percent is {text}, over 100; nothing was saved"
        )
    return mark


class StoreQuizMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    # ---------------------------------------------------------- quizzes
    def create_quiz(
        self, title: str, pass_mark_percent: str, *, created_by: str
    ) -> int:
        clean_title = _required(title, "the quiz title")
        mark = _pass_mark(pass_mark_percent)
        actor = _required(created_by, "who created the quiz")
        for row in self.db.execute(
            "SELECT title FROM guideline_quizzes WHERE withdrawn_at IS NULL"
        ):
            if identity_key(row["title"]) == identity_key(clean_title):
                raise StoreError(
                    f"a standing quiz titled {row['title']!r} already "
                    "exists; nothing was saved"
                )
        cursor = self.db.execute(
            "INSERT INTO guideline_quizzes (title, pass_mark_percent, "
            "created_by, created_at) VALUES (?, ?, ?, ?)",
            (clean_title, format(mark.normalize(), "f"), actor, now_iso()),
        )
        self.db.commit()
        quiz_id = int(cursor.lastrowid or 0)
        self._event(None, None, "quiz_created", actor, clean_title)
        return quiz_id

    def _quiz_row(self, quiz_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM guideline_quizzes WHERE id = ?", (quiz_id,)
        ).fetchone()
        if row is None:
            raise StoreError(f"quiz {quiz_id} not found; nothing was saved")
        return row

    def _standing_quiz(self, quiz_id: int) -> sqlite3.Row:
        row = self._quiz_row(quiz_id)
        if row["withdrawn_at"]:
            raise StoreError(
                f"quiz {row['title']!r} is withdrawn; restore it "
                "before adding to it; nothing was saved"
            )
        return row

    def add_quiz_question(
        self, quiz_id: int, prompt: str, expected_answer: str, *, created_by: str
    ) -> int:
        self._standing_quiz(quiz_id)
        clean_prompt = _required(prompt, "the question prompt")
        clean_expected = _required(expected_answer, "the expected answer")
        actor = _required(created_by, "who wrote the question")
        for row in self.db.execute(
            "SELECT prompt FROM quiz_questions WHERE quiz_id = ? "
            "AND withdrawn_at IS NULL",
            (quiz_id,),
        ):
            if identity_key(row["prompt"]) == identity_key(clean_prompt):
                raise StoreError(
                    f"this quiz already asks {row['prompt']!r}; nothing was saved"
                )
        cursor = self.db.execute(
            "INSERT INTO quiz_questions (quiz_id, prompt, "
            "expected_answer, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (quiz_id, clean_prompt, clean_expected, actor, now_iso()),
        )
        self.db.commit()
        return int(cursor.lastrowid or 0)

    def record_quiz_attempt(
        self,
        quiz_id: int,
        labeler_id: int,
        answers: dict[int, str],
        *,
        recorded_by: str,
    ) -> int:
        quiz = self._standing_quiz(quiz_id)
        actor = _required(recorded_by, "who recorded the attempt")
        labeler = next(
            (row for row in self.list_labelers() if row["id"] == labeler_id),
            None,
        )
        if labeler is None:
            raise StoreError(f"labeler {labeler_id} not found; nothing was saved")
        if labeler.get("status") == "left":
            raise StoreError(
                f"{labeler['name']} left the team "
                f"({labeler.get('left_date') or labeler['left_at']}: "
                f"{labeler['left_reason']}) and takes no new quiz "
                "attempt; nothing was saved. Reactivate them on the "
                "Labelers screen if that record is wrong"
            )
        questions = list(
            self.db.execute(
                "SELECT * FROM quiz_questions WHERE quiz_id = ? "
                "AND withdrawn_at IS NULL ORDER BY id",
                (quiz_id,),
            )
        )
        if not questions:
            raise StoreError(
                "this quiz has no standing questions to answer; nothing was saved"
            )
        graded: list[tuple[int, str, int]] = []
        for number, question in enumerate(questions, start=1):
            given = canonical_name(answers.get(int(question["id"]), ""))
            if not given:
                raise StoreError(
                    f"the answer to question {number} "
                    f"({question['prompt']!r}) is blank; every question "
                    "needs an answer; nothing was saved"
                )
            correct = (
                1
                if given.casefold()
                == canonical_name(question["expected_answer"]).casefold()
                else 0
            )
            graded.append((int(question["id"]), given, correct))
        cursor = self.db.execute(
            "INSERT INTO quiz_attempts (quiz_id, labeler_id, "
            "labeler_name, correct_count, total_count, "
            "pass_mark_percent, recorded_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                quiz_id,
                labeler_id,
                labeler["name"],
                sum(correct for _, _, correct in graded),
                len(graded),
                str(quiz["pass_mark_percent"]),
                actor,
                now_iso(),
            ),
        )
        attempt_id = int(cursor.lastrowid or 0)
        self.db.executemany(
            "INSERT INTO quiz_answers (attempt_id, question_id, "
            "given_answer, correct) VALUES (?, ?, ?, ?)",
            [
                (attempt_id, question_id, given, correct)
                for question_id, given, correct in graded
            ],
        )
        self.db.commit()
        self._event(
            None, None, "quiz_attempt", actor, f"{labeler['name']} on {quiz['title']}"
        )
        return attempt_id

    # ------------------------------------------------- withdraw/restore
    def _transition(
        self,
        table: str,
        row_id: int,
        what: str,
        reason: str,
        actor: str,
        *,
        withdraw: bool,
    ) -> None:
        clean_reason = _required(reason, f"why {what}")
        clean_actor = _required(actor, "who recorded it")
        row = self.db.execute(
            f"SELECT withdrawn_at FROM {table} WHERE id = ?", (row_id,)
        ).fetchone()
        if row is None:
            raise StoreError(f"{what} {row_id} not found; nothing was saved")
        if withdraw and row["withdrawn_at"]:
            raise StoreError(f"{what} {row_id} is already withdrawn")
        if not withdraw and not row["withdrawn_at"]:
            raise StoreError(f"{what} {row_id} is not withdrawn")
        if withdraw:
            self.db.execute(
                f"UPDATE {table} SET withdrawn_at = ?, withdrawn_by = ?, "
                "withdraw_reason = ? WHERE id = ?",
                (now_iso(), clean_actor, clean_reason, row_id),
            )
        else:
            self.db.execute(
                f"UPDATE {table} SET withdrawn_at = NULL, "
                "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
                (row_id,),
            )
        self._event(
            None,
            None,
            "quiz_withdrawn" if withdraw else "quiz_restored",
            clean_actor,
            f"{clean_reason} ({what} {row_id})",
        )
        self.db.commit()

    def list_quiz_decision_events(self) -> list[EventRow]:
        """Every quiz creation, attempt, withdrawal, and restore,
        newest first; a restore clears the withdrawn fields on the
        row, so this register is where the decision stays."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('quiz_created', 'quiz_attempt', 'quiz_withdrawn', "
                "'quiz_restored') ORDER BY id DESC"
            )
        ]

    def withdraw_quiz(self, quiz_id: int, reason: str, actor: str) -> None:
        self._transition(
            "guideline_quizzes", quiz_id, "quiz", reason, actor, withdraw=True
        )

    def restore_quiz(self, quiz_id: int, reason: str, actor: str) -> None:
        row = self._quiz_row(quiz_id)
        for other in self.db.execute(
            "SELECT title FROM guideline_quizzes WHERE withdrawn_at IS NULL "
            "AND id != ?",
            (quiz_id,),
        ):
            if identity_key(other["title"]) == identity_key(row["title"]):
                raise StoreError(
                    f"a standing quiz titled {other['title']!r} already "
                    "exists; this one stays withdrawn"
                )
        self._transition(
            "guideline_quizzes", quiz_id, "quiz", reason, actor, withdraw=False
        )

    def _child_row(self, table: str, quiz_id: int, row_id: int, what: str) -> None:
        self._quiz_row(quiz_id)
        row = self.db.execute(
            f"SELECT quiz_id FROM {table} WHERE id = ?", (row_id,)
        ).fetchone()
        if row is None or int(row["quiz_id"]) != quiz_id:
            raise StoreError(
                f"{what} {row_id} is not part of quiz {quiz_id}; nothing was saved"
            )

    def withdraw_quiz_question(
        self, quiz_id: int, question_id: int, reason: str, actor: str
    ) -> None:
        self._child_row("quiz_questions", quiz_id, question_id, "question")
        self._transition(
            "quiz_questions", question_id, "question", reason, actor, withdraw=True
        )

    def restore_quiz_question(
        self, quiz_id: int, question_id: int, reason: str, actor: str
    ) -> None:
        self._child_row("quiz_questions", quiz_id, question_id, "question")
        row = self.db.execute(
            "SELECT prompt FROM quiz_questions WHERE id = ?", (question_id,)
        ).fetchone()
        for other in self.db.execute(
            "SELECT prompt FROM quiz_questions WHERE quiz_id = ? "
            "AND withdrawn_at IS NULL AND id != ?",
            (quiz_id, question_id),
        ):
            if identity_key(other["prompt"]) == identity_key(row["prompt"]):
                raise StoreError(
                    f"this quiz already asks {other['prompt']!r}; "
                    "the withdrawn copy stays withdrawn"
                )
        self._transition(
            "quiz_questions", question_id, "question", reason, actor, withdraw=False
        )

    def withdraw_quiz_attempt(
        self, quiz_id: int, attempt_id: int, reason: str, actor: str
    ) -> None:
        self._child_row("quiz_attempts", quiz_id, attempt_id, "attempt")
        self._transition(
            "quiz_attempts", attempt_id, "attempt", reason, actor, withdraw=True
        )

    def restore_quiz_attempt(
        self, quiz_id: int, attempt_id: int, reason: str, actor: str
    ) -> None:
        self._child_row("quiz_attempts", quiz_id, attempt_id, "attempt")
        self._transition(
            "quiz_attempts", attempt_id, "attempt", reason, actor, withdraw=False
        )
