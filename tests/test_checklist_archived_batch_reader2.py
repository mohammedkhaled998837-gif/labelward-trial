"""Delivery checklist of an archived batch is read-only.

Hand expectation first: one task, adjudicated positive, and a
checklist the lead declared before delivery -- "Final labels
exported" done 2026-12-19 by Sara, "Client sign-off" missing --
so standing 2, done 1, missing 1, 50.00% and not ready. The batch
is finished, delivered and archived read-only. After that, adding
an item, correcting the missing one to done, and withdrawing the
done one must each be refused naming the archive, and the standing
must stay 2/1/1 at 50.00%, while reading the checklist still
works. Restoring the batch makes the same correction work:
2/2, 100.00%, ready.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ChecklistArchivedBatchTest(unittest.TestCase):
    def test_archived_batch_checklist_cannot_change(self) -> None:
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
        done_id = store.add_delivery_checklist_item(
            batch_id,
            "Final labels exported",
            "Sara",
            "2026-12-20",
            "done",
            "QA lead",
            done_date="2026-12-19",
            done_by="Sara",
        )
        missing_id = store.add_delivery_checklist_item(
            batch_id, "Client sign-off", "Mona", "2026-12-20", "missing", "QA lead"
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["missing"]), (2, 1, 1)
        )
        self.assertEqual(str(report["percent_done"]), "50.00")
        self.assertFalse(report["ready"])

        store.archive_batch(batch_id, "QA lead", "delivered for December")

        with self.assertRaises(StoreError) as caught:
            store.add_delivery_checklist_item(
                batch_id, "Extra sheet", "Sara", "2026-12-21", "missing", "QA lead"
            )
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.correct_delivery_checklist_item(
                batch_id,
                missing_id,
                "Client sign-off",
                "Mona",
                "2026-12-20",
                "done",
                "sign-off arrived",
                "QA lead",
                done_date="2026-12-20",
                done_by="Mona",
            )
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.withdraw_delivery_checklist_item(
                batch_id, done_id, "entered twice", "QA lead"
            )
        self.assertIn("archived", str(caught.exception))

        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["missing"]), (2, 1, 1)
        )
        self.assertEqual(str(report["percent_done"]), "50.00")
        self.assertFalse(report["ready"])

        store.restore_batch(batch_id, "QA lead", "sign-off to record")
        store.correct_delivery_checklist_item(
            batch_id,
            missing_id,
            "Client sign-off",
            "Mona",
            "2026-12-20",
            "done",
            "sign-off arrived",
            "QA lead",
            done_date="2026-12-20",
            done_by="Mona",
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["missing"]), (2, 2, 0)
        )
        self.assertEqual(str(report["percent_done"]), "100.00")
        self.assertTrue(report["ready"])


if __name__ == "__main__":
    unittest.main()
