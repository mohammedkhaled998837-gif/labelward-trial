"""Training work cannot be recorded after the labeler left.

Hand expectation: Sara and Omar each disagree with the final on
both items, so Sara's session has 2 exercises. She answers the
first (positive, matching the final) while on the team: 1 of 2
answered. Sara then leaves on 2026-12-15 (moved away). Answering
the second exercise in her name after that, and marking her
attendance, are both refused naming her, the left date and the
reason -- the same refusal creating a session for her already
gives -- and the session still shows 1 of 2 answered with no
attendance. If the leaving record was wrong and she is
reactivated, the same answer and attendance record normally:
2 of 2 answered.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class TrainingAnswerAfterLeftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "training-after-left-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.sara_id = sara["id"]
        omar_id = omar["id"]
        self.store.assign_batch(batch_id, [self.sara_id, omar_id], 2)
        for item in self.store.list_items(batch_id):
            for labeler_id in (self.sara_id, omar_id):
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (item["id"], labeler_id),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": "negative"}])
            self.store.adjudicate(
                item["id"], [{"label": "positive"}], "lead decision", "QA lead"
            )
        self.session = self.store.create_training_session(
            self.sara_id, "December refresher", "accuracy bar", "80", "QA lead"
        )
        self.assertEqual(self.session["total"], 2)
        first, second = self.session["exercises"]
        self.second_id = second["id"]
        answered = self.store.answer_training_exercise(first["id"], "positive", "Sara")
        self.assertEqual(answered["after_answered"], 1)
        self.store.mark_labeler_left(
            self.sara_id, "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_answer_and_attendance_after_left_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.answer_training_exercise(self.second_id, "positive", "Sara")
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        with self.assertRaises(StoreError):
            self.store.mark_training_attendance(self.session["id"], "QA lead")
        session = self.store.get_training_session(self.session["id"])
        assert session is not None
        self.assertEqual(session["after_answered"], 1)
        self.assertEqual(session["total"], 2)
        self.assertIsNone(session["attended_at"])

        self.store.reactivate_labeler(self.sara_id, "record was wrong", "QA lead")
        answered = self.store.answer_training_exercise(
            self.second_id, "positive", "Sara"
        )
        self.assertEqual(answered["after_answered"], 2)
        attended = self.store.mark_training_attendance(self.session["id"], "QA lead")
        self.assertIsNotNone(attended["attended_at"])


if __name__ == "__main__":
    unittest.main()
