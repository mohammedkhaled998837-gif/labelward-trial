"""Printable guideline quizzes list.

Hand-calculated first: quiz A, pass mark 75, 4 questions. Sara
answers 3 of 4 right = 75.00% pass at the mark; Omar answers 2 of
4 = 50.00% fail, then retakes 4 of 4 = 100.00% pass. So A shows
attempted 2, latest passed 2. Quiz B, pass mark 50, 2 questions,
nobody attempted: attempted 0, latest passed 0. Quiz C is
withdrawn with a reason, named but outside the standing count.
List: quizzes 3, standing 2, withdrawn 1, latest passed 2. The
list print and CSV read the same list_quizzes as the screen and
never name an expected answer.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay

QUESTIONS = [
    ("Praise with no complaint is?", "positive"),
    ("No opinion either way is?", "neutral"),
    ("Sarcasm about a broken item is?", "negative"),
    ("Stronger praise than complaint is?", "positive"),
]


class QuizListPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        self.sara = int(sara["id"])
        omar, _ = self.store.add_labeler("Omar")
        self.omar = int(omar["id"])

    def tearDown(self) -> None:
        self.day.close()

    def attempt(self, quiz_id: int, labeler_id: int, answers: list[str]) -> None:
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        standing = [q for q in quiz["questions"] if not q["withdrawn_at"]]
        self.store.record_quiz_attempt(
            quiz_id,
            labeler_id,
            dict(
                zip(
                    [int(q["id"]) for q in standing],
                    answers,
                    strict=True,
                )
            ),
            recorded_by="QA lead",
        )

    def test_printable_list_same_rows_as_screen_and_csv(self) -> None:
        store, day = self.store, self.day
        quiz_a = store.create_quiz("=Quiz <b>3640</b>", "75", created_by="QA lead")
        for prompt, expected in QUESTIONS:
            store.add_quiz_question(quiz_a, prompt, expected, created_by="QA lead")
        self.attempt(quiz_a, self.sara, ["positive", "neutral", "negative", "x"])
        self.attempt(quiz_a, self.omar, ["positive", "neutral", "x", "x"])
        self.attempt(quiz_a, self.omar, ["positive", "neutral", "negative", "positive"])
        quiz_b = store.create_quiz("Quiet quiz", "50", created_by="QA lead")
        store.add_quiz_question(quiz_b, "First?", "yes", created_by="QA lead")
        store.add_quiz_question(quiz_b, "Second?", "no", created_by="QA lead")
        quiz_c = store.create_quiz("<Old> quiz", "60", created_by="QA lead")
        store.withdraw_quiz(quiz_c, "replaced <guide>", "QA lead")

        status, page = day.get("/quiz")
        self.assertEqual(status, 200)
        self.assertIn("/quiz/print", page)
        self.assertIn("/quiz.csv", page)

        status, sheet = day.get("/quiz/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable guideline quizzes", sheet)
        for text in (
            "Quizzes 3",
            "Standing 2",
            "Withdrawn 1",
            "Latest passed 2",
            "=Quiz &lt;b&gt;3640&lt;/b&gt;",
            "75%",
            "Quiet quiz",
            "50%",
            "&lt;Old&gt; quiz",
            "withdrawn: replaced &lt;guide&gt;",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3640</b>", sheet)
        self.assertNotIn("expected", sheet.lower())
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw, _ = day.request("GET", "/quiz.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 3)
        by_title = {row["quiz"]: row for row in rows}
        self.assertIn("'=Quiz <b>3640</b>", by_title)
        row_a = by_title["'=Quiz <b>3640</b>"]
        self.assertEqual(row_a["pass_mark_percent"], "75")
        self.assertEqual(row_a["questions"], "4")
        self.assertEqual(row_a["labelers_attempted"], "2")
        self.assertEqual(row_a["latest_passed"], "2")
        self.assertEqual(row_a["standing"], "standing")
        row_b = by_title["Quiet quiz"]
        self.assertEqual(row_b["questions"], "2")
        self.assertEqual(row_b["labelers_attempted"], "0")
        self.assertEqual(row_b["latest_passed"], "0")
        row_c = by_title["<Old> quiz"]
        self.assertEqual(row_c["standing"], "withdrawn")
        self.assertEqual(row_c["withdraw_reason"], "replaced <guide>")
        self.assertNotIn("expected", raw.decode("utf-8").lower())

    def test_empty_list_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/quiz/print")
            self.assertEqual(status, 200)
            self.assertIn("Quizzes 0", sheet)
            self.assertIn("No guideline quizzes yet.", sheet)
            self.assertNotIn("<form", sheet)
            status, raw, _ = day.request("GET", "/quiz.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.decode("utf-8").strip().splitlines()), 1)
        finally:
            day.close()
