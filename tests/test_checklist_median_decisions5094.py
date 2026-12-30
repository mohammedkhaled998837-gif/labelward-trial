"""Median delivery checklist decisions per batch beside register.

Hand first: Alpha5094 3 recorded delivery checklist decisions,
Beta5094 1, Gamma5094 2, quiet batch none outside; sorted
1/2/3 median 2.00 beside Decisions 6. Delta5094 4 makes
sorted 1/2/3/4 median 2.50 beside Decisions 10. Empty
undefined, CSV header only with new last column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.delivery_checklist_decisions_print import (
    median_delivery_checklist_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ChecklistMedian5094Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if decisions == 0:
            return
        item = self.store.add_delivery_checklist_item(
            batch_id, "Sign-off", "Lead5094", "2027-02-10", "missing", "Lead5094"
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_delivery_checklist_item(
                    batch_id, item, "not needed", "Mona5094"
                )
            else:
                self.store.restore_delivery_checklist_item(
                    batch_id, item, "needed again", "Karim5094"
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_delivery_checklist_decisions_per_batch([]))
        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median delivery checklist decisions per batch: undefined", sheet)
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "item",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_delivery_checklist_decisions_per_batch",
                    "median_all_delivery_checklist_decisions_per_actor",
                ]
            ],
        )

        self.batch("Alpha5094", 3)
        self.batch("Beta5094", 1)
        self.batch("Gamma5094", 2)
        self.batch("Quiet5094", 0)
        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median delivery checklist decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[8] for row in rows[1:]], ["2.00"] * 6)
        # Mona5094 recorded 3 decisions and Karim5094 recorded 3:
        # sorted 3/3, actor median 3.00 on every row.
        self.assertEqual([row[9] for row in rows[1:]], ["3.00"] * 6)

        self.batch("Delta5094", 4)
        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median delivery checklist decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[8] for row in rows[1:]], ["2.50"] * 10)
        # Mona5094 and Karim5094 recorded 5 each: actor median 5.00.
        self.assertEqual([row[9] for row in rows[1:]], ["5.00"] * 10)


if __name__ == "__main__":
    unittest.main()
