"""Median standing quiz attempt percent, hand-calculated first.

Pass mark 75 typed by the leader, 4 questions. Sara 3/4 = 75.00%,
Omar 2/4 = 50.00%, Omar retake 4/4 = 100.00%: standing percents
50, 75, 100, so the median attempt percent is 75.00%. Mina 1/4 =
25.00% makes 25, 50, 75, 100, median (50 + 75) / 2 = 62.50%.
Withdrawing Mina's attempt puts it outside the median, back to
75.00%. No standing attempt: median undefined, never 0.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

QUESTIONS = [
    ("A review saying 'not bad' is?", "positive"),
    ("A review with no opinion is?", "neutral"),
    ("Sarcasm praising a broken item is?", "negative"),
    ("Mixed praise and complaint, stronger praise is?", "positive"),
]
ALL_RIGHT = ["positive", "neutral", "negative", "positive"]


class QuizMedianAttemptTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "Mina"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = int(row["id"])

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue], referer: str) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def attempt(self, quiz_id: int, name: str, right: int) -> None:
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        answers = ALL_RIGHT[:right] + ["x"] * (4 - right)
        fields: dict[str, FieldValue] = {
            "labeler_id": str(self.ids[name]),
            "recorded_by": "QA lead",
        }
        for question, answer in zip(quiz["questions"], answers, strict=True):
            fields[f"answer_{question['id']}"] = answer
        self.post(f"/quiz/{quiz_id}/attempts", fields, f"/quiz/{quiz_id}")

    def test_median_attempt_percent_screen_print_csv(self) -> None:
        self.post(
            "/quiz",
            {
                "title": "Sentiment guidelines v3",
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
        self.attempt(quiz_id, "Sara", 3)
        self.attempt(quiz_id, "Omar", 2)
        self.attempt(quiz_id, "Omar", 4)
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        self.assertEqual(quiz["median_attempt_percent"], "75.00")

        self.attempt(quiz_id, "Mina", 1)
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        self.assertEqual(quiz["median_attempt_percent"], "62.50")

        status, page = self.day.get(f"/quiz/{quiz_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median attempt percent", page)
        self.assertIn("62.50%", page)

        status, sheet = self.day.get(f"/quiz/{quiz_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Median attempt percent</td><td>62.50%", sheet)

        status, raw, _ = self.day.request("GET", f"/quiz/{quiz_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        column = rows[0].index("median_attempt_percent")
        self.assertEqual([row[column] for row in rows[1:]], ["62.50"] * 4)

        mina = next(a for a in quiz["attempts"] if a["labeler_name"] == "Mina")
        self.store.withdraw_quiz_attempt(
            quiz_id, int(mina["id"]), "recorded twice", "QA lead"
        )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        self.assertEqual(quiz["median_attempt_percent"], "75.00")

        empty_id = self.store.create_quiz("Empty quiz", "50", created_by="QA lead")
        empty = self.store.get_quiz(empty_id)
        assert empty is not None
        self.assertIsNone(empty["median_attempt_percent"])
        status, sheet = self.day.get(f"/quiz/{empty_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Median attempt percent</td><td>undefined", sheet)
        status, page = self.day.get(f"/quiz/{empty_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median attempt percent: undefined", page)


if __name__ == "__main__":
    unittest.main()
