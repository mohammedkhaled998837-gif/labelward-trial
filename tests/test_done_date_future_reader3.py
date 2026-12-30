"""Done work cannot be dated tomorrow; planned dates stay free.

Hand expectation: today is 2027-01-11. A delivery checklist item
marked done on 2027-01-12 (the one-day typo) is refused naming
the date, and nothing is saved; the same item done today
2027-01-11 records, and a missing item due tomorrow 2027-01-12
still records because a due date is planned, not happened. A
queue entry done tomorrow is refused the same way.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.import_csv import parse_csv
from labelward.queue_common import QueueEntryFields, checked_queue_fields
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DoneDateFutureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nd-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "done-date-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_done_tomorrow_refused_planned_free(self) -> None:
        store, batch_id = self.store, self.batch_id
        with mock.patch.object(store_common, "today", lambda: date(2027, 1, 11)):
            with self.assertRaises(StoreError) as caught:
                store.add_delivery_checklist_item(
                    batch_id,
                    "Export files",
                    "Mona Owner",
                    "2027-01-15",
                    "done",
                    "QA lead",
                    done_date="2027-01-12",
                    done_by="Sara Finisher",
                )
            self.assertIn("2027-01-12", str(caught.exception))

            entry = QueueEntryFields(
                1,
                "Omar",
                "2027-01-10",
                "redo",
                "done",
                "2027-01-12",
                "Omar",
                "redone",
            )
            with self.assertRaises(StoreError) as queue_caught:
                checked_queue_fields(entry, "rework", "assignee", {1}, "no item")
            self.assertIn("2027-01-12", str(queue_caught.exception))

            store.add_delivery_checklist_item(
                batch_id,
                "Export files",
                "Mona Owner",
                "2027-01-15",
                "done",
                "QA lead",
                done_date="2027-01-11",
                done_by="Sara Finisher",
            )
            store.add_delivery_checklist_item(
                batch_id,
                "Send invoice",
                "Mona Owner",
                "2027-01-12",
                "missing",
                "QA lead",
            )
        report = store.delivery_checklist(batch_id)
        self.assertEqual(len(report["rows"]), 2)


if __name__ == "__main__":
    unittest.main()
