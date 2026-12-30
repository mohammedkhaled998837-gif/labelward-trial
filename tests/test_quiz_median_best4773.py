"""Median best guideline-quiz percent, hand-calculated first.

Four questions. Best standing percents: Sara 3/4 = 75.00,
Omar 4/4 = 100.00, Mona 2/4 = 50.00. Sorted 50/75/100, so the
median best is 75.00%. Karl 1/4 = 25.00 makes 25/50/75/100,
median (50+75)/2 = 62.50%. No attempts: undefined, not zero.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

QUESTIONS = [("Q1?", "a"), ("Q2?", "b"), ("Q3?", "c"), ("Q4?", "d")]


class QuizMedianBestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "Mona", "Karl"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = int(row["id"])

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue], referer: str) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def make_quiz(self) -> int:
        self.post(
            "/quiz",
            {
                "title": "Median quiz",
                "pass_mark_percent": "75",
                "created_by": "QA lead",
            },
            "/quiz",
        )
        quiz_id = int(self.store.list_quizzes()[0]["id"])
        for prompt, expected in QUESTIONS:
            self.post(
                f"/quiz/{quiz_id}/questions",
                {
                    "prompt": prompt,
                    "expected_answer": expected,
                    "created_by": "QA lead",
                },
                f"/quiz/{quiz_id}",
            )
        return quiz_id

    def attempt(self, quiz_id: int, name: str, correct: int) -> None:
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        answers = ["a", "b", "c", "d"]
        fields: dict[str, FieldValue] = {
            "labeler_id": str(self.ids[name]),
            "recorded_by": "QA lead",
        }
        for i, question in enumerate(quiz["questions"]):
            fields[f"answer_{question['id']}"] = answers[i] if i < correct else "x"
        self.post(f"/quiz/{quiz_id}/attempts", fields, f"/quiz/{quiz_id}")

    def csv_median(self) -> str:
        status, raw, _ = self.day.request("GET", "/quiz.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        return rows[0]["median_best_percent"]

    def test_median_best_screen_print_csv(self) -> None:
        quiz_id = self.make_quiz()
        status, page = self.day.get("/quiz")
        self.assertEqual(status, 200)
        self.assertIn("Median best", page)
        self.assertIn("undefined", page)
        self.assertEqual(self.csv_median(), "")

        self.attempt(quiz_id, "Sara", 3)
        self.attempt(quiz_id, "Omar", 4)
        self.attempt(quiz_id, "Mona", 2)
        for path in (
            "/quiz",
            f"/quiz/{quiz_id}",
            "/quiz/print",
            f"/quiz/{quiz_id}/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("75.00%", page, path)
        self.assertEqual(self.csv_median(), "75.00")

        self.attempt(quiz_id, "Karl", 1)
        for path in (
            "/quiz",
            f"/quiz/{quiz_id}",
            "/quiz/print",
            f"/quiz/{quiz_id}/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("62.50%", page, path)
        self.assertEqual(self.csv_median(), "62.50")


if __name__ == "__main__":
    unittest.main()
