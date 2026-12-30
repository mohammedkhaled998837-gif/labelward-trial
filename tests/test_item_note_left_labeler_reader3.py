"""Item note cannot be written today by a labeler who left.

Hand expectation: Sara is assigned to t-1, then recorded as left
on 2026-12-15. A note is stamped with today's moment, so it
cannot be work she did before leaving: writing one in her name
is refused naming 2026-12-15 and nothing is saved. Omar, still
on the team and assigned to the same item, writes his note and
the standing open count is exactly 1.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemNoteLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.sara_id = sara["id"]
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)

    def tearDown(self) -> None:
        self.day.close()

    def test_left_labeler_note_refused(self) -> None:
        store, batch_id = self.store, self.batch_id
        store.mark_labeler_left(self.sara_id, "moved abroad", "QA lead", "2026-12-15")
        with self.assertRaises(StoreError) as caught:
            store.add_item_note(
                batch_id, "t-1", "Sara", "question", "Is sarcasm positive?"
            )
        self.assertIn("2026-12-15", str(caught.exception))
        self.assertEqual(store.item_notes(batch_id)["open_count"], 0)

        store.add_item_note(batch_id, "t-1", "Omar", "flag", "Text truncated")
        self.assertEqual(store.item_notes(batch_id)["open_count"], 1)


if __name__ == "__main__":
    unittest.main()
