"""Median batch-identity decisions per actor across batches.

Hand first: Alpha5292 renamed 3 batches, Beta5292 1, Gamma5292
2, and one deletion records no actor and stays outside; sorted
1/2/3 median 2.00 beside Decisions 7. Delta5292 4 renames
makes sorted 1/2/3/4 median 2.50 beside Decisions 11. Empty
undefined, CSV header only with the new last column.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.all_batch_identity_decisions_print import (
    median_all_batch_identity_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllBatchIdentityMedianActor5292Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def rename(self, name: str, actor: str, times: int) -> None:
        batch_id = self.batch(name)
        for step in range(1, times + 1):
            self.store.rename_batch(batch_id, f"{name} R{step}", actor)

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_all_batch_identity_decisions_per_actor([]))
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median batch-identity decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/batch-identity-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_batch_identity_decisions_per_batch",
                    "median_all_batch_identity_decisions_per_actor",
                ]
            ],
        )

        self.rename("One5292", "Alpha5292", 2)
        self.rename("Two5292", "Alpha5292", 1)
        self.rename("Three5292", "Beta5292", 1)
        self.rename("Four5292", "Gamma5292", 2)
        gone = self.batch("Gone5292")
        self.store.delete_batch(gone, "Gone5292")
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertIn("Decisions 7 = Renamed 6 + Deleted 1", sheet)
        self.assertIn(
            "Median batch-identity decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/batch-identity-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 8)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 7)

        self.rename("Five5292", "Delta5292", 4)
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertIn("Decisions 11 = Renamed 10 + Deleted 1", sheet)
        self.assertIn(
            "Median batch-identity decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/batch-identity-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 11)


if __name__ == "__main__":
    unittest.main()
