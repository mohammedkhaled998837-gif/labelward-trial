"""Gold writes refuse an archived (read-only) batch.

Hand expectation: one real task excluded, one gold task G1 added,
batch archived. Importing G2 and withdrawing G1 must both refuse
naming the archive, and the gold list stays exactly [G1 active] --
the same refusal add_gold_task and assign_gold already give.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GoldArchivedReader3Test(unittest.TestCase):
    def test_gold_import_and_status_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "gold-archived", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        gold_id = store.add_gold_task(batch_id, "G1", "known", "positive", "QA lead")
        for item in store.list_items(batch_id):
            store.exclude_item(item["id"], "client withdrew", "QA lead")
        store.archive_batch(batch_id, "QA lead", "finished and filed")

        with self.assertRaises(StoreError) as caught:
            store.import_gold_csv(
                batch_id,
                b"external_id,text,expected_label\nG2,known two,negative\n",
                "QA lead",
            )
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.set_gold_status(batch_id, gold_id, "withdrawn", "QA lead", "wrong")
        self.assertIn("archived", str(caught.exception))

        gold = store.list_gold(batch_id)
        self.assertEqual(
            [(row["external_id"], row["status"]) for row in gold],
            [("G1", "active")],
        )


if __name__ == "__main__":
    unittest.main()
