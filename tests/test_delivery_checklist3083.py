"""Batch delivery checklist the leader declares, item by item.

Hand-calculated first: three declared items, one done and two
missing, is 1/3 = 33.33% and not ready, with the missing items
named. Correcting one to done is 2/3 = 66.67%, still not ready.
Correcting the last is 3/3 = 100.00% and ready. Withdrawing a
done item leaves standing 2/2 ready with 1 withdrawn named;
restoring returns 3/3. An empty checklist has percent undefined
and is not ready: ready needs at least one declared item, all
done. No checklist is imposed and no state is preselected.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DeliveryChecklistTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "checklist-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, item: str, owner: str, due: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_delivery_checklist_item(
                self.batch_id, item, owner, due, state, "QA lead", **kw
            )
        )

    def test_ready_only_when_every_declared_item_done(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.delivery_checklist(batch_id)
        self.assertEqual(empty["standing"], 0)
        self.assertIsNone(empty["percent_done"])
        self.assertFalse(empty["ready"])

        first = self.add(
            "Final labels exported",
            "Sara",
            "2027-01-10",
            "done",
            done_date="2027-01-09",
            done_by="Sara",
        )
        second = self.add("Quality report attached", "Omar", "2027-01-11", "missing")
        third = self.add("=Client sign-off", "Mona", "2027-01-12", "missing")

        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["missing"]), (3, 1, 2)
        )
        self.assertEqual(str(report["percent_done"]), "33.33")
        self.assertFalse(report["ready"])
        self.assertEqual(
            report["missing_items"],
            ["Quality report attached", "=Client sign-off"],
        )

        store.correct_delivery_checklist_item(
            batch_id,
            third,
            "=Client sign-off",
            "Mona",
            "2027-01-12",
            "done",
            "client replied",
            "QA lead",
            done_date="2027-01-12",
            done_by="Mona",
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(str(report["percent_done"]), "66.67")
        self.assertFalse(report["ready"])

        store.correct_delivery_checklist_item(
            batch_id,
            second,
            "Quality report attached",
            "Omar",
            "2027-01-11",
            "done",
            "report attached",
            "QA lead",
            done_date="2027-01-11",
            done_by="Omar",
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(str(report["percent_done"]), "100.00")
        self.assertTrue(report["ready"])
        self.assertEqual(report["missing_items"], [])

        store.withdraw_delivery_checklist_item(
            batch_id, first, "export superseded", "QA lead"
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["withdrawn"]), (2, 2, 1)
        )
        self.assertTrue(report["ready"])
        store.restore_delivery_checklist_item(
            batch_id, first, "export stands", "QA lead"
        )
        report = store.delivery_checklist(batch_id)
        self.assertEqual((report["standing"], report["done"]), (3, 3))
        self.assertTrue(report["ready"])

        status, page = day.get(f"/batch/{batch_id}/delivery-checklist")
        self.assertEqual(status, 200)
        self.assertIn("Delivery checklist", page)
        self.assertIn("ready to deliver", page)
        self.assertIn("100.00%", page)
        # No state is preselected for the leader.
        self.assertNotIn('value="done" selected', page)
        self.assertNotIn('value="missing" selected', page)
        status, batch_page = day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/delivery-checklist", batch_page)

        status, raw = day.get(f"/batch/{batch_id}/delivery-checklist.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        self.assertEqual({r["state"] for r in rows}, {"done"})
        self.assertEqual({r["ready"] for r in rows}, {"yes"})
        # A formula-shaped item name is escaped in the export.
        self.assertIn("'=Client sign-off", {r["item"] for r in rows})

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        self.add("Final labels exported", "Sara", "2027-01-10", "missing")
        bad = [
            # Same item twice, even in another case.
            ("final labels exported", "Sara", "2027-01-10", "missing", {}),
            ("", "Sara", "2027-01-10", "missing", {}),
            ("Notes", "", "2027-01-10", "missing", {}),
            ("Notes", "Sara", "", "missing", {}),
            ("Notes", "Sara", "10/01/2027", "missing", {}),
            ("Notes", "Sara", "2027-01-10", "", {}),
            ("Notes", "Sara", "2027-01-10", "pending", {}),
            # Done without when/who; missing carrying a done date.
            ("Notes", "Sara", "2027-01-10", "done", {}),
            (
                "Notes",
                "Sara",
                "2027-01-10",
                "done",
                {"done_date": "2027-01-09"},
            ),
            (
                "Notes",
                "Sara",
                "2027-01-10",
                "missing",
                {"done_date": "2027-01-09", "done_by": "Sara"},
            ),
        ]
        for item, owner, due, state, kw in bad:
            with self.assertRaises(StoreError, msg=(item, owner, due, state)):
                self.add(item, owner, due, state, **kw)
        with self.assertRaises(StoreError):
            store.add_delivery_checklist_item(
                999999, "Notes", "Sara", "2027-01-10", "missing", "QA lead"
            )
        with self.assertRaises(StoreError):
            store.withdraw_delivery_checklist_item(
                batch_id, 999999, "reason", "QA lead"
            )
        report = store.delivery_checklist(batch_id)
        self.assertEqual((report["standing"], report["missing"]), (1, 1))
        self.assertFalse(report["ready"])


if __name__ == "__main__":
    unittest.main()
