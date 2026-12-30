"""Median withdrawn-label decisions per batch beside register.

Hand first: Alpha5044 3 withdrawals, Beta5044 1, Gamma5044 2,
quiet batch none outside; sorted 1/2/3 median 2.00 beside
Decisions 6. Delta5044 4 makes sorted 1/2/3/4 median 2.50.
Empty undefined, CSV header only with new last column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.all_withdrawn_label_decisions_print import (
    median_withdrawn_label_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class WithdrawnLabelMedian5044Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, withdrawals: int) -> None:
        rows = "id,text\n" + "".join(f"t-{i},x{i}\n" for i in range(1, 6))
        result = parse_csv(rows, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labeler, _ = self.store.add_labeler(name + " labeler")
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        assignments = [
            row["id"]
            for row in self.store.assignments_for_labeler(labeler["id"])
            if row["batch_id"] == batch_id
        ]
        for assignment_id in assignments:
            self.store.submit(assignment_id, [{"label": "positive"}])
        for assignment_id in assignments[:withdrawals]:
            self.assertTrue(self.store.withdraw_label(assignment_id, "Lead5044"))

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_withdrawn_label_decisions_per_batch([]))
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median withdrawn-label decisions per batch: undefined", sheet)
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_withdrawn_label_decisions_per_batch",
                    "median_all_withdrawn_label_decisions_per_actor",
                ]
            ],
        )

        self.batch("Alpha5044", 3)
        self.batch("Beta5044", 1)
        self.batch("Gamma5044", 2)
        self.batch("Quiet5044", 0)
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median withdrawn-label decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[5] for row in rows[1:]], ["6.00"] * 6)

        self.batch("Delta5044", 4)
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median withdrawn-label decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[5] for row in rows[1:]], ["10.00"] * 10)


if __name__ == "__main__":
    unittest.main()
