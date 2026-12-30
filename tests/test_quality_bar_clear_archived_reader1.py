"""Clearing the quality bar refuses an archived (read-only) batch.

Hand expectation: one task, Sara and Omar both label it positive,
so it is final. The leader sets a 90% quality bar, then archives
the finished batch. While archived, clearing the bar must refuse
naming the archive (setting a bar already refuses), and the bar
stays 90. After restore with a reason, clearing works and the
bar is gone.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityBarClearArchivedReader1Test(unittest.TestCase):
    def test_clear_quality_bar_refuses_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "quality-bar-archived", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        for labeler in (sara, omar):
            for assignment in store.assignments_for_labeler(labeler["id"]):
                store.submit(assignment["id"], [{"label": "positive"}])
        store.set_quality_bar(batch_id, "90", "QA lead")
        store.archive_batch(batch_id, "QA lead", "finished and filed")

        with self.assertRaises(StoreError) as caught:
            store.clear_quality_bar(batch_id, "QA lead")
        self.assertIn("archived", str(caught.exception))
        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["quality_bar_percent"], 90.0)

        store.restore_batch(batch_id, "QA lead", "client asked for a fix")
        store.clear_quality_bar(batch_id, "QA lead")
        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertIsNone(batch["quality_bar_percent"])


if __name__ == "__main__":
    unittest.main()
