"""Median calibration decisions per batch beside register.

Hand first: Alpha5065 3 recorded calibration decisions,
Beta5065 1, Gamma5065 2, quiet batch none outside; sorted
1/2/3 median 2.00 beside Decisions 6. Delta5065 4 makes
sorted 1/2/3/4 median 2.50 beside Decisions 10. Empty
undefined, CSV header only with new last column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.calibration_decisions_print import (
    median_calibration_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationMedian5065Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if decisions == 0:
            return
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        entry = self.store.add_calibration_entry(
            batch_id,
            "CAL-5065",
            "2027-01-15",
            "Mona5065",
            items["t-1"],
            "consensus",
            "positive",
            "agreed positive",
            "QA lead",
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_calibration_entry(
                    batch_id, entry, "wrong session", "Mona5065"
                )
            else:
                self.store.restore_calibration_entry(
                    batch_id, entry, "session confirmed", "Karim5065"
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_calibration_decisions_per_batch([]))
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median calibration decisions per batch: undefined", sheet)
        status, raw = self.day.get("/calibration/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "session",
                    "task",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_calibration_decisions_per_batch",
                    "median_all_calibration_decisions_per_actor",
                ]
            ],
        )

        self.batch("Alpha5065", 3)
        self.batch("Beta5065", 1)
        self.batch("Gamma5065", 2)
        self.batch("Quiet5065", 0)
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median calibration decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/calibration/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[9] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[10] for row in rows[1:]], ["3.00"] * 6)

        self.batch("Delta5065", 4)
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median calibration decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/calibration/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[9] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[10] for row in rows[1:]], ["5.00"] * 10)


if __name__ == "__main__":
    unittest.main()
