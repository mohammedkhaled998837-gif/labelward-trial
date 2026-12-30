"""Reading guideline quizzes: questions, attempts, summary, CSV."""

import io
from decimal import Decimal

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell
from .store_contract import StoreContract
from .store_quiz import (
    QuizAttemptRow,
    QuizQuestionRow,
    QuizRow,
    QuizSummaryRow,
    _percent_text,
)


class StoreQuizReadMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    def list_quizzes(self) -> list[QuizRow]:
        return [
            quiz
            for row in self.db.execute("SELECT id FROM guideline_quizzes ORDER BY id")
            if (quiz := self.get_quiz(int(row["id"]))) is not None
        ]

    def get_quiz(self, quiz_id: int) -> QuizRow | None:
        row = self.db.execute(
            "SELECT * FROM guideline_quizzes WHERE id = ?", (quiz_id,)
        ).fetchone()
        if row is None:
            return None
        questions: list[QuizQuestionRow] = [
            {
                "id": int(q["id"]),
                "quiz_id": quiz_id,
                "prompt": str(q["prompt"]),
                "expected_answer": str(q["expected_answer"]),
                "created_by": str(q["created_by"]),
                "created_at": str(q["created_at"]),
                "withdrawn_at": q["withdrawn_at"],
                "withdrawn_by": q["withdrawn_by"],
                "withdraw_reason": q["withdraw_reason"],
            }
            for q in self.db.execute(
                "SELECT * FROM quiz_questions WHERE quiz_id = ? ORDER BY id",
                (quiz_id,),
            )
        ]
        attempts: list[QuizAttemptRow] = []
        for a in self.db.execute(
            "SELECT * FROM quiz_attempts WHERE quiz_id = ? ORDER BY id",
            (quiz_id,),
        ):
            correct = int(a["correct_count"])
            total = int(a["total_count"])
            percent = Decimal(correct) * 100 / Decimal(total)
            attempts.append(
                {
                    "id": int(a["id"]),
                    "quiz_id": quiz_id,
                    "labeler_id": int(a["labeler_id"]),
                    "labeler_name": str(a["labeler_name"]),
                    "correct": correct,
                    "total": total,
                    "percent": _percent_text(percent),
                    "pass_mark_percent": str(a["pass_mark_percent"]),
                    "result": (
                        "pass"
                        if percent >= Decimal(str(a["pass_mark_percent"]))
                        else "fail"
                    ),
                    "recorded_by": str(a["recorded_by"]),
                    "created_at": str(a["created_at"]),
                    "withdrawn_at": a["withdrawn_at"],
                    "withdrawn_by": a["withdrawn_by"],
                    "withdraw_reason": a["withdraw_reason"],
                }
            )
        summary: dict[int, QuizSummaryRow] = {}
        for attempt in attempts:
            if attempt["withdrawn_at"]:
                continue
            entry = summary.setdefault(
                attempt["labeler_id"],
                {
                    "labeler_id": attempt["labeler_id"],
                    "labeler_name": attempt["labeler_name"],
                    "attempts": 0,
                    "best_percent": "0.00",
                    "latest_result": attempt["result"],
                },
            )
            entry["attempts"] += 1
            if Decimal(attempt["percent"]) > Decimal(entry["best_percent"]):
                entry["best_percent"] = attempt["percent"]
            entry["latest_result"] = attempt["result"]
        standing_percents = sorted(
            Decimal(a["correct"]) * 100 / Decimal(a["total"])
            for a in attempts
            if not a["withdrawn_at"]
        )
        median_attempt_percent: str | None = None
        if standing_percents:
            middle = len(standing_percents) // 2
            if len(standing_percents) % 2:
                median = standing_percents[middle]
            else:
                median = (standing_percents[middle - 1] + standing_percents[middle]) / 2
            median_attempt_percent = _percent_text(median)
        return {
            "id": quiz_id,
            "title": str(row["title"]),
            "pass_mark_percent": str(row["pass_mark_percent"]),
            "created_by": str(row["created_by"]),
            "created_at": str(row["created_at"]),
            "withdrawn_at": row["withdrawn_at"],
            "withdrawn_by": row["withdrawn_by"],
            "withdraw_reason": row["withdraw_reason"],
            "questions": questions,
            "attempts": attempts,
            "summary": sorted(
                summary.values(), key=lambda r: r["labeler_name"].casefold()
            ),
            "median_attempt_percent": median_attempt_percent,
        }

    def quiz_attempts_csv(self, quiz_id: int) -> bytes:
        quiz = self.get_quiz(quiz_id)
        if quiz is None:
            raise StoreError(f"quiz {quiz_id} not found")
        buffer = io.StringIO()
        writer = csv_writer(buffer)
        writer.writerow(
            [
                "quiz",
                "labeler",
                "attempt",
                "recorded_at",
                "correct",
                "total",
                "percent",
                "pass_mark_percent",
                "result",
                "standing",
                "median_attempt_percent",
            ]
        )
        for attempt in quiz["attempts"]:
            writer.writerow(
                [
                    _csv_cell(quiz["title"]),
                    _csv_cell(attempt["labeler_name"]),
                    attempt["id"],
                    attempt["created_at"],
                    attempt["correct"],
                    attempt["total"],
                    attempt["percent"],
                    attempt["pass_mark_percent"],
                    attempt["result"],
                    "withdrawn" if attempt["withdrawn_at"] else "standing",
                    quiz["median_attempt_percent"] or "",
                ]
            )
        return buffer.getvalue().encode("utf-8")
