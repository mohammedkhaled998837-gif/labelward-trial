"""Median batch-identity decisions per batch in the register.

Hand-calculated first: Alpha5053 renamed three times (3 recorded
decisions under its current name), Beta5053 renamed once (1),
Gamma5053 renamed once then deleted, so its rename row joins to
no name and its deletion detail names it (the two recorded rows
carry two different printed keys, 1 and 1), and a quiet batch
with no identity decision is outside. Counts 3/1/1/1 sorted
1/1/1/3, median (1+1)/2 = 1.00 beside Decisions 6. Adding
Delta5053 renamed twice (2) makes counts 1/1/1/2/3, median
1.00 beside Decisions 8. Empty register: undefined, CSV
header only with the median column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_batch_identity_decisions_print import (
    median_batch_identity_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchIdentityMedianDecisions5053Test(unittest.TestCase):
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

    def test_median_beside_register_counts(self) -> None:
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median batch-identity decisions per batch: undefined", sheet)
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

        alpha = self.batch("Alpha5053")
        self.store.rename_batch(alpha, "Alpha Two5053", "Lead5053")
        self.store.rename_batch(alpha, "Alpha Three5053", "Lead5053")
        self.store.rename_batch(alpha, "Alpha Four5053", "Lead5053")
        beta = self.batch("Beta5053")
        self.store.rename_batch(beta, "Beta Two5053", "Lead5053")
        gamma = self.batch("Gamma5053")
        self.store.rename_batch(gamma, "Gamma Two5053", "Lead5053")
        self.store.delete_batch(gamma, "Gamma Two5053")
        self.batch("Quiet5053")

        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6 = Renamed 5 + Deleted 1", sheet)
        self.assertIn("Median batch-identity decisions per batch: 1.00", sheet)
        status, raw = self.day.get("/batch-identity-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-2], "median_batch_identity_decisions_per_batch")
        self.assertEqual([row[-2] for row in rows[1:]], ["1.00"] * 6)
        self.assertEqual(rows[0][-1], "median_all_batch_identity_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["5.00"] * 6)

        delta = self.batch("Delta5053")
        self.store.rename_batch(delta, "Delta Two5053", "Lead5053")
        self.store.rename_batch(delta, "Delta Three5053", "Lead5053")
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 8 = Renamed 7 + Deleted 1", sheet)
        self.assertIn("Median batch-identity decisions per batch: 1.00", sheet)

    def test_median_unit_counts(self) -> None:
        def row(name: str | None, detail: str) -> dict[str, object]:
            return {"batch_name": name, "detail": detail}

        entries = [
            row("A", "x"),
            row("A", "y"),
            row("A", "z"),
            row("B", "x"),
            row("C", "x"),
            row("C", "y"),
        ]
        self.assertEqual(
            median_batch_identity_decisions_per_batch(entries),
            Fraction(2),
        )
        self.assertIsNone(median_batch_identity_decisions_per_batch([]))


if __name__ == "__main__":
    unittest.main()
