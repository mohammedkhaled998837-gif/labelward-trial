"""Guideline quiz per labeler, hand-calculated first.

Quiz "Sentiment guidelines v3", pass mark 75 percent typed by the
leader, 4 questions. Sara answers 3 of 4 right = 75.00%, pass (at
the mark passes). Omar answers 2 of 4 = 50.00%, fail; his retake
4 of 4 = 100.00%, pass. Summary: Sara 1 attempt, best 75.00,
latest pass; Omar 2 attempts, best 100.00, latest pass.
Withdrawing Omar's retake leaves latest fail; restoring returns.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from labelward.store_common import StoreError
from tests.http_helper import FieldValue, HttpDay

QUESTIONS = [
    ("A review saying 'not bad' is?", "positive"),
    ("A review with no opinion is?", "neutral"),
    ("Sarcasm praising a broken item is?", "negative"),
    ("Mixed praise and complaint, stronger praise is?", "positive"),
]


class QuizTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        self.sara = int(sara["id"])
        omar, _ = self.store.add_labeler("=Omar")
        self.omar = int(omar["id"])

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str = "/quiz"
    ) -> str:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)
        return str(location)

    def make_quiz(self) -> int:
        self.post(
            "/quiz",
            {
                "title": "Sentiment guidelines v3",
                "pass_mark_percent": "75",
                "created_by": "QA lead",
            },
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
                referer=f"/quiz/{quiz_id}",
            )
        return quiz_id

    def attempt(self, quiz_id: int, labeler_id: int, answers: list[str]) -> None:
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        fields: dict[str, FieldValue] = {
            "labeler_id": str(labeler_id),
            "recorded_by": "QA lead",
        }
        for question, answer in zip(quiz["questions"], answers, strict=True):
            fields[f"answer_{question['id']}"] = answer
        self.post(f"/quiz/{quiz_id}/attempts", fields, referer=f"/quiz/{quiz_id}")

    def test_scores_pass_mark_and_summary(self) -> None:
        quiz_id = self.make_quiz()
        self.attempt(
            quiz_id, self.sara, ["Positive", " neutral ", "negative", "negative"]
        )
        self.attempt(quiz_id, self.omar, ["positive", "neutral", "positive", "x"])
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        by_name = {row["labeler_name"]: row for row in quiz["summary"]}
        self.assertEqual(by_name["Sara"]["attempts"], 1)
        self.assertEqual(by_name["Sara"]["best_percent"], "75.00")
        self.assertEqual(by_name["Sara"]["latest_result"], "pass")
        self.assertEqual(by_name["=Omar"]["best_percent"], "50.00")
        self.assertEqual(by_name["=Omar"]["latest_result"], "fail")
        attempts = {(a["labeler_name"]): a for a in quiz["attempts"]}
        self.assertEqual(attempts["Sara"]["correct"], 3)
        self.assertEqual(attempts["Sara"]["total"], 4)
        self.assertEqual(attempts["Sara"]["pass_mark_percent"], "75")

        self.attempt(
            quiz_id, self.omar, ["positive", "neutral", "negative", "positive"]
        )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        omar = next(r for r in quiz["summary"] if r["labeler_name"] == "=Omar")
        self.assertEqual(omar["attempts"], 2)
        self.assertEqual(omar["best_percent"], "100.00")
        self.assertEqual(omar["latest_result"], "pass")

        status, page = self.day.get(f"/quiz/{quiz_id}")
        self.assertEqual(status, 200)
        self.assertIn("75.00", page)
        self.assertIn("pass", page)

        status, raw, _ = self.day.request("GET", f"/quiz/{quiz_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 4)  # header + 3 attempts
        self.assertIn("'=Omar", [row[1] for row in rows[1:]])

        retake = max(a["id"] for a in quiz["attempts"])
        self.post(
            f"/quiz/{quiz_id}/attempts/{retake}/withdraw",
            {"reason": "recorded twice", "actor": "QA lead"},
            referer=f"/quiz/{quiz_id}",
        )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        omar = next(r for r in quiz["summary"] if r["labeler_name"] == "=Omar")
        self.assertEqual(omar["attempts"], 1)
        self.assertEqual(omar["latest_result"], "fail")
        self.post(
            f"/quiz/{quiz_id}/attempts/{retake}/restore",
            {"reason": "it was real", "actor": "QA lead"},
            referer=f"/quiz/{quiz_id}",
        )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        omar = next(r for r in quiz["summary"] if r["labeler_name"] == "=Omar")
        self.assertEqual(omar["latest_result"], "pass")

    def test_refusals_name_the_gap_and_save_nothing(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.create_quiz("Blank mark", "", created_by="QA lead")
        self.assertIn("pass mark", str(caught.exception))
        with self.assertRaises(StoreError):
            self.store.create_quiz("Over", "101", created_by="QA lead")
        self.assertEqual(self.store.list_quizzes(), [])

        quiz_id = self.make_quiz()
        with self.assertRaises(StoreError) as caught:
            self.store.create_quiz(
                "sentiment GUIDELINES v3", "50", created_by="QA lead"
            )
        self.assertIn("already", str(caught.exception))
        with self.assertRaises(StoreError):
            self.store.add_quiz_question(
                quiz_id, QUESTIONS[0][0], "positive", created_by="QA lead"
            )
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        answers = {int(q["id"]): "positive" for q in quiz["questions"]}
        answers[int(quiz["questions"][1]["id"])] = "  "
        with self.assertRaises(StoreError) as caught:
            self.store.record_quiz_attempt(
                quiz_id, self.sara, answers, recorded_by="QA lead"
            )
        self.assertIn("question 2", str(caught.exception))
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        self.assertEqual(quiz["attempts"], [])

        empty_id = self.store.create_quiz("Empty", "50", created_by="QA lead")
        with self.assertRaises(StoreError) as caught:
            self.store.record_quiz_attempt(
                empty_id, self.sara, {}, recorded_by="QA lead"
            )
        self.assertIn("no standing questions", str(caught.exception))

        self.store.withdraw_quiz(quiz_id, "superseded", "QA lead")
        with self.assertRaises(StoreError) as caught:
            self.store.add_quiz_question(
                quiz_id, "New?", "positive", created_by="QA lead"
            )
        self.assertIn("withdrawn", str(caught.exception))
        self.store.restore_quiz(quiz_id, "still current", "QA lead")
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        self.assertIsNone(quiz["withdrawn_at"])

    def test_restore_question_over_standing_same_prompt_refused(self) -> None:
        quiz_id = self.make_quiz()
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        first_id = int(quiz["questions"][0]["id"])
        self.store.withdraw_quiz_question(quiz_id, first_id, "rewording", "QA lead")
        self.store.add_quiz_question(
            quiz_id, QUESTIONS[0][0].upper(), "positive", created_by="QA lead"
        )
        with self.assertRaises(StoreError) as caught:
            self.store.restore_quiz_question(quiz_id, first_id, "undo", "QA lead")
        self.assertIn("already asks", str(caught.exception))
        quiz = self.store.get_quiz(quiz_id)
        assert quiz is not None
        standing = [q for q in quiz["questions"] if not q["withdrawn_at"]]
        self.assertEqual(len(standing), 4)


if __name__ == "__main__":
    unittest.main()
