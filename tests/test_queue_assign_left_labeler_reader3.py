"""Queue work cannot be newly assigned to a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). Assigning
the adjudicated disagreement t-1 to her in the rework queue is
refused naming her, the left date and reason, and nothing is
saved -- the same refusal new assignments and quiz attempts
already give. Assigning it to Omar, still on the team, records
one open entry; correcting only its note afterwards still works.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class QueueAssignLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "queue-left-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        self.item_id = self.store.list_items(batch_id)[0]["id"]
        for labeler, label in ((sara["id"], "positive"), (omar["id"], "negative")):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                (self.item_id, labeler),
            ).fetchone()
            self.store.submit(int(assignment["id"]), [{"label": label}])
        self.store.adjudicate(
            self.item_id, [{"label": "positive"}], "lead decision", "QA lead"
        )
        self.store.mark_labeler_left(
            sara["id"], "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_assign_to_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_rework_queue_item(
                self.batch_id,
                self.item_id,
                "Sara",
                "2026-12-20",
                "redo against the final",
                "open",
                "QA lead",
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        self.assertEqual(self.store.rework_queue(self.batch_id)["rows"], [])

        entry_id = self.store.add_rework_queue_item(
            self.batch_id,
            self.item_id,
            "Omar",
            "2026-12-20",
            "redo against the final",
            "open",
            "QA lead",
        )
        self.store.correct_rework_queue_item(
            self.batch_id,
            entry_id,
            self.item_id,
            "Omar",
            "2026-12-20",
            "redo against the final, checked twice",
            "open",
            "note clarified",
            "QA lead",
        )
        rows = self.store.rework_queue(self.batch_id)["rows"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["assignee"], "Omar")
        self.assertEqual(rows[0]["note"], "redo against the final, checked twice")


if __name__ == "__main__":
    unittest.main()
