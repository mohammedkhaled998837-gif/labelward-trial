"""Reopening a training session cannot resurrect pending work
for a labeler who left.

Hand expectation: Sara and Omar each disagree with the final on
both items, so each session has 2 exercises. Both sessions are
cancelled while both are on the team. Sara then leaves on
2026-12-15 (moved away). Reopening Sara's cancelled session is
refused naming her, the left date and the reason -- creating,
answering, or attending training for her already refuses the
same way -- and her session stays cancelled. Reopening Omar's
cancelled session records normally: status open, 2 exercises.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class TrainingReopenLeftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "training-reopen-left-batch", "classification", LABELS, "csv", result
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
        self.sara_session = self.store.create_training_session(
            self.sara_id, "Sara refresher", "accuracy bar", "80", "QA lead"
        )
        self.omar_session = self.store.create_training_session(
            omar_id, "Omar refresher", "accuracy bar", "80", "QA lead"
        )
        self.assertEqual(self.sara_session["total"], 2)
        self.assertEqual(self.omar_session["total"], 2)
        for session in (self.sara_session, self.omar_session):
            cancelled = self.store.cancel_training_session(
                session["id"], "QA lead", "postponed"
            )
            self.assertEqual(cancelled["status"], "cancelled")
        self.store.mark_labeler_left(
            self.sara_id, "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_reopen_after_left_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.reopen_training_session(
                self.sara_session["id"], "QA lead", "resume training"
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        session = self.store.get_training_session(self.sara_session["id"])
        assert session is not None
        self.assertEqual(session["status"], "cancelled")

        reopened = self.store.reopen_training_session(
            self.omar_session["id"], "QA lead", "resume training"
        )
        self.assertEqual(reopened["status"], "open")
        self.assertEqual(reopened["total"], 2)


if __name__ == "__main__":
    unittest.main()
