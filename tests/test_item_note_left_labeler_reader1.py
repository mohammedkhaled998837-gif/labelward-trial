"""A new item note cannot be written for a labeler who left.

Hand expectation: Sara and Omar are assigned t-1. Sara writes one
question while active, then leaves on 2026-12-15 (moved away). A
second, different question in her name after that is refused naming
her, the left date and reason, and nothing is saved: standing notes
stay 1 open, 0 answered, 0.00%. Omar, still active, can still flag
the same item, taking standing notes to 2 open. Sara's earlier note
stays and can still be answered by the leader.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemNoteLeftLabelerTest(unittest.TestCase):
    def test_note_after_leaving_refused_history_kept(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "note-left-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = store.add_labeler("Omar")
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        first = store.add_item_note(
            batch_id, "t-1", "Sara", "question", "Is sarcasm positive here?"
        )
        store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )
        with self.assertRaises(StoreError) as caught:
            store.add_item_note(batch_id, "t-1", "Sara", "flag", "Text looks truncated")
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (1, 0))
        self.assertEqual(report["answered_percent"], "0.00")

        store.add_item_note(batch_id, "t-1", "Omar", "flag", "Text looks truncated")
        store.answer_item_note(first, "Yes, label the intent", "QA lead")
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (1, 1))
        self.assertEqual(report["answered_percent"], "50.00")


if __name__ == "__main__":
    unittest.main()
