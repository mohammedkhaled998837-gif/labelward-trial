"""Withdrawing a final correction on an archived batch is refused.

Hand expectation first: one task adjudicated positive and delivered
as version 1, then corrected to negative on a new fact, which makes
version 2 current and the final negative. The finished batch is
archived read-only. Withdrawing the correction while archived must
be refused naming the archive, and nothing may move: the final stays
negative, version 2 stays current, and the correction stays current.
Restoring the batch makes the same withdrawal work: the final is
positive again, version 1 is current again, and the correction is
withdrawn.
"""

import unittest

from labelward import exporters
from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class CorrectionWithdrawArchivedTest(unittest.TestCase):
    def test_archived_batch_correction_cannot_be_withdrawn(self) -> None:
        store = Store(":memory:")
        result = parse_csv("id,text\nt-1,hello\n", LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "december-delivery", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        item_id = store.list_items(batch_id)[0]["id"]
        store.adjudicate(
            item_id,
            [{"label": "positive", "bbox": None, "coord": None}],
            "the greeting is positive",
            "QA lead",
        )
        exporters.make_delivery(store, batch_id, "csv", created_by="QA lead")
        correction = exporters.correct_final(
            store,
            item_id,
            [{"label": "negative", "bbox": None, "coord": None}],
            "the client sent the full thread",
            "in context it is a complaint",
            "QA lead",
        )
        self.assertEqual(correction["previous_version_no"], 1)
        self.assertEqual(correction["version_no"], 2)
        final = store.item_state(item_id)["final"]
        assert final is not None
        self.assertEqual(final["label"], "negative")

        store.archive_batch(batch_id, "QA lead", "delivered for December")

        with self.assertRaises(StoreError) as caught:
            exporters.withdraw_final_correction(
                store, correction["id"], "the thread was for another task", "QA lead"
            )
        self.assertIn("archived", str(caught.exception))
        final = store.item_state(item_id)["final"]
        assert final is not None
        self.assertEqual(final["label"], "negative")
        current = store.current_delivery_version(batch_id)
        assert current is not None
        self.assertEqual(current["version_no"], 2)
        recorded = store.get_final_correction(correction["id"])
        assert recorded is not None
        self.assertEqual(recorded["status"], "current")

        store.restore_batch(batch_id, "QA lead", "withdraw the correction")
        withdrawn = exporters.withdraw_final_correction(
            store, correction["id"], "the thread was for another task", "QA lead"
        )
        self.assertEqual(withdrawn["status"], "withdrawn")
        final = store.item_state(item_id)["final"]
        assert final is not None
        self.assertEqual(final["label"], "positive")
        current = store.current_delivery_version(batch_id)
        assert current is not None
        self.assertEqual(current["version_no"], 1)
        store.close()


if __name__ == "__main__":
    unittest.main()
