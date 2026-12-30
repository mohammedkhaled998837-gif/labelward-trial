"""A training session cannot be created for a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away) after one
adjudicated disagreement (she said negative, the final is
positive). Creating a training session for her is refused naming
her, the left date and reason, and nothing is saved -- the same
refusal new assignments, quiz attempts and queue work already
give. Omar, still on the team, with the same disagreement shape
gets a session with exactly 2 exercises (both adjudicated
items he took part in).
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class TrainingSessionLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "training-left-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.sara_id = sara["id"]
        self.omar_id = omar["id"]
        self.store.assign_batch(batch_id, [self.sara_id, self.omar_id], 2)
        items = self.store.list_items(batch_id)
        # t-1: Sara negative vs final positive (her disagreement).
        # t-2: Omar negative vs final positive (his disagreement).
        answers = {
            items[0]["id"]: {self.sara_id: "negative", self.omar_id: "positive"},
            items[1]["id"]: {self.sara_id: "positive", self.omar_id: "negative"},
        }
        for item in items:
            for labeler_id, label in answers[item["id"]].items():
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (item["id"], labeler_id),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": label}])
            self.store.adjudicate(
                item["id"], [{"label": "positive"}], "lead decision", "QA lead"
            )
        self.store.mark_labeler_left(
            self.sara_id, "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_create_for_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.create_training_session(
                self.sara_id,
                "December refresher",
                "accuracy bar",
                "80",
                "QA lead",
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        self.assertEqual(self.store.list_training_sessions(), [])

        session = self.store.create_training_session(
            self.omar_id,
            "December refresher",
            "accuracy bar",
            "80",
            "QA lead",
        )
        self.assertEqual(session["labeler_name"], "Omar")
        sessions = self.store.list_training_sessions()
        self.assertEqual(len(sessions), 1)
        exercises = self.store.db.execute(
            "SELECT COUNT(*) AS n FROM training_exercises WHERE session_id = ?",
            (session["id"],),
        ).fetchone()
        self.assertEqual(int(exercises["n"]), 2)


if __name__ == "__main__":
    unittest.main()
