"""Shift handover notes: open items handed to the next shift.

Hand-calculated first: one handover, 4 items; closing 1 leaves
open 3, done 1, done percent 25.00. Reopening it returns open 4,
done 0, 0.00. A handover with no standing items shows the percent
undefined, never 0. Duplicate standing item text and a second
acknowledgement are refused by name; a withdrawn handover refuses
new items, closing, and acknowledgement until restored.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class HandoverTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def test_handover_week(self) -> None:
        store = self.store
        hid = store.create_handover(
            "2027-01-04 night",
            from_name="Sara",
            to_name="Omar",
            note="Batch 12 disagreements waiting",
            created_by="QA lead",
        )
        items = [
            store.add_handover_item(hid, text, owner=owner, created_by="Sara")
            for text, owner in [
                ("Adjudicate batch 12 leftovers", "Omar"),
                ("Check gold answers for Mona", "Omar"),
                ("=Recheck span batch", "Lina"),
                ("Send wage statement", "QA lead"),
            ]
        ]
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (4, 0))
        self.assertEqual(row["done_percent"], "0.00")
        self.assertIsNone(row["acknowledged_by"])

        store.acknowledge_handover(hid, actor="Omar")
        with self.assertRaises(StoreError):
            store.acknowledge_handover(hid, actor="Omar")

        store.close_handover_item(hid, items[0], actor="Omar")
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (3, 1))
        self.assertEqual(row["done_percent"], "25.00")
        with self.assertRaises(StoreError):
            store.close_handover_item(hid, items[0], actor="Omar")

        store.reopen_handover_item(hid, items[0], reason="still blocked", actor="Omar")
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (4, 0))
        self.assertEqual(row["done_percent"], "0.00")

        with self.assertRaises(StoreError):
            store.add_handover_item(
                hid,
                "adjudicate batch 12 leftovers",
                owner="Omar",
                created_by="Sara",
            )
        with self.assertRaises(StoreError):
            store.create_handover(
                "2027-01-04 night",
                from_name="sara",
                to_name="omar",
                note="again",
                created_by="QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_handover_item(hid, "  ", owner="Omar", created_by="Sara")

        status, page = self.day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("2027-01-04 night", page)
        status, page = self.day.get(f"/handover/{hid}")
        self.assertEqual(status, 200)
        self.assertIn("Adjudicate batch 12 leftovers", page)
        self.assertIn("acknowledged by Omar", page)
        status, csv_text = self.day.get(f"/handover/{hid}.csv")
        self.assertEqual(status, 200)
        self.assertIn("'=Recheck span batch", csv_text)
        self.assertEqual(csv_text.count("\n"), 5)

        empty = store.create_handover(
            "2027-01-05 day",
            from_name="Omar",
            to_name="Sara",
            note="nothing open",
            created_by="QA lead",
        )
        row = store.get_handover(empty)
        assert row is not None
        self.assertIsNone(row["done_percent"])

        store.withdraw_handover(hid, "wrong shift", "QA lead")
        with self.assertRaises(StoreError):
            store.add_handover_item(hid, "late item", owner="Omar", created_by="Sara")
        with self.assertRaises(StoreError):
            store.close_handover_item(hid, items[1], actor="Omar")
        store.restore_handover(hid, "right shift after all", "QA lead")
        store.close_handover_item(hid, items[1], actor="Omar")
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (3, 1))


if __name__ == "__main__":
    unittest.main()
