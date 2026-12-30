"""Printable guideline quiz sheet, hand-calculated first.

Pass mark 60 typed by the lead, 5 standing questions (a 6th is
withdrawn). Amina 3/5 = 60.00% pass at the mark. =Bilal 2/5 =
40.00% fail, retake 5/5 = 100.00% pass. Carmen 1/5 = 20.00% then
withdrawn, so outside every count. Standing: labelers attempted 2,
latest passed 2, latest pass share 100.00%, standing attempts 3,
withdrawn attempts 1, standing questions 5, withdrawn questions 1.
An empty quiz shows the share undefined, never 0. Expected answers
never print.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

QUESTIONS = [
    ("Praise only is?", "positive"),
    ("No opinion is?", "neutral"),
    ("Sarcasm is?", "negative"),
    ("Stronger praise is?", "positive"),
    ("Stronger complaint is?", "negative"),
]


class QuizPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Amina", "=Bilal", "<Carmen>"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = int(row["id"])

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue], referer: str) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def attempt(self, quiz_id: int, name: str, answers: list[str]) -> None:
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        standing = [q for q in quiz["questions"] if not q["withdrawn_at"]]
        fields: dict[str, FieldValue] = {
            "labeler_id": str(self.ids[name]),
            "recorded_by": "QA lead",
        }
        for question, answer in zip(standing, answers, strict=True):
            fields[f"answer_{question['id']}"] = answer
        self.post(f"/quiz/{quiz_id}/attempts", fields, f"/quiz/{quiz_id}")

    def test_printable_quiz_sheet(self) -> None:
        self.post(
            "/quiz",
            {
                "title": "Sentiment <quiz> v4",
                "pass_mark_percent": "60",
                "created_by": "QA lead",
            },
            "/quiz",
        )
        quiz_id = int(self.store.list_quizzes()[0]["id"])
        for prompt, expected in QUESTIONS + [("Old wording is?", "neutral")]:
            self.post(
                f"/quiz/{quiz_id}/questions",
                {
                    "prompt": prompt,
                    "expected_answer": expected,
                    "created_by": "QA lead",
                },
                f"/quiz/{quiz_id}",
            )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        old_id = int(quiz["questions"][-1]["id"])
        self.store.withdraw_quiz_question(quiz_id, old_id, "reworded", "QA lead")
        self.attempt(quiz_id, "Amina", ["positive", "neutral", "negative", "x", "x"])
        self.attempt(quiz_id, "=Bilal", ["positive", "neutral", "x", "x", "x"])
        self.attempt(
            quiz_id,
            "=Bilal",
            ["positive", "neutral", "negative", "positive", "negative"],
        )
        self.attempt(quiz_id, "<Carmen>", ["positive", "x", "x", "x", "x"])
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        carmen = next(a for a in quiz["attempts"] if a["labeler_name"] == "<Carmen>")
        self.store.withdraw_quiz_attempt(
            quiz_id, int(carmen["id"]), "recorded twice", "QA lead"
        )

        status, page = self.day.get(f"/quiz/{quiz_id}")
        self.assertEqual(status, 200)
        self.assertIn(f'href="/quiz/{quiz_id}/print"', page)
        self.assertIn("Printable guideline quiz sheet", page)

        status, sheet = self.day.get(f"/quiz/{quiz_id}/print")
        self.assertEqual(status, 200)
        for needle in (
            "Printable guideline quiz sheet",
            "Sentiment &lt;quiz&gt; v4",
            "60%",
            "Amina",
            "60.00%",
            "=Bilal",
            "100.00%",
            "40.00%",
            "recorded twice",
            "reworded",
            "@media print",
            "Prepared by / date",
            "Reviewed by / date",
        ):
            self.assertIn(needle, sheet)
        self.assertIn("Labelers attempted</td><td>2", sheet)
        self.assertIn("Latest attempt passed</td><td>2", sheet)
        self.assertIn("Latest pass share</td><td>100.00%", sheet)
        self.assertIn("Standing attempts</td><td>3", sheet)
        self.assertIn("Withdrawn attempts (outside counts)</td><td>1", sheet)
        self.assertIn("Standing questions</td><td>5", sheet)
        self.assertIn("Withdrawn questions (outside counts)</td><td>1", sheet)
        self.assertIn("&lt;Carmen&gt;", sheet)
        for banned in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(banned, sheet)
        # Blind on paper: no expected answer column or values as answers.
        self.assertNotIn("Expected answer", sheet)

        status, raw, _ = self.day.request("GET", f"/quiz/{quiz_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertIn("'=Bilal", [row[1] for row in rows[1:]])

        empty_id = self.store.create_quiz("Empty quiz", "50", created_by="QA lead")
        status, sheet = self.day.get(f"/quiz/{empty_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Latest pass share</td><td>undefined", sheet)
        self.assertIn("No attempts yet.", sheet)

        status, _ = self.day.get("/quiz/999999/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
