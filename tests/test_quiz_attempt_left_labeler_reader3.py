"""Quiz attempt for a labeler who left, hand expectation first.

Sara left the team on 2026-12-15 (recorded, reason "moved").
Recording a guideline-quiz attempt for her today must be refused
naming her and the leaving, with nothing saved: the quiz is a
before-work check, and a left labeler gets no new assignments.
Omar, still on the team, answers the one question right:
1/1 = 100.00%, pass at the 75 mark, and he is the only summary
row.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class QuizAttemptLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.sara = int(sara["id"])
        omar, _ = self.store.add_labeler("Omar")
        self.omar = int(omar["id"])
        self.store.mark_labeler_left(
            self.sara, "moved", "QA lead", left_date="2026-12-15"
        )
        self.quiz_id = self.store.create_quiz(
            "Sentiment guidelines v3", "75", created_by="QA lead"
        )
        self.question_id = self.store.add_quiz_question(
            self.quiz_id,
            "A review saying 'not bad' is?",
            "positive",
            created_by="QA lead",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_left_labeler_attempt_refused_active_records(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.record_quiz_attempt(
                self.quiz_id,
                self.sara,
                {self.question_id: "positive"},
                recorded_by="QA lead",
            )
        self.assertIn("Sara", str(caught.exception))
        self.assertIn("left", str(caught.exception))
        quiz = self.store.get_quiz(self.quiz_id)
        assert quiz is not None
        self.assertEqual(quiz["attempts"], [])
        self.assertEqual(quiz["summary"], [])

        self.store.record_quiz_attempt(
            self.quiz_id,
            self.omar,
            {self.question_id: "positive"},
            recorded_by="QA lead",
        )
        quiz = self.store.get_quiz(self.quiz_id)
        assert quiz is not None
        self.assertEqual(len(quiz["attempts"]), 1)
        self.assertEqual(quiz["attempts"][0]["percent"], "100.00")
        self.assertEqual(quiz["attempts"][0]["result"], "pass")
        self.assertEqual([row["labeler_name"] for row in quiz["summary"]], ["Omar"])


if __name__ == "__main__":
    unittest.main()
