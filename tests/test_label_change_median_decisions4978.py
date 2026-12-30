"""Median label-change decisions per batch beside the register.

Hand-calculated first: Alpha4978 records 3 label-change
decisions, Beta4978 records 1, Gamma4978 records 2, and a quiet
batch records none and stays out. Counts sorted 1/2/3, so the
median is 2.00 beside Decisions 6 on the printable register and
every CSV row. Adding Delta4978 with 4 decisions makes counts
1/2/3/4, median (2+3)/2 = 2.50. Empty is undefined, never 0.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_label_change_decisions_print import (
    median_label_change_decisions_per_batch,
    median_label_change_decisions_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelChangeMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        return int(batch_id)

    def test_median_beside_register_and_csv(self) -> None:
        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median label-change decisions per batch: undefined", sheet)
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_label_change_decisions_per_batch",
                    "median_all_label_change_decisions_per_actor",
                ]
            ],
        )

        alpha = self.batch("Alpha4978")
        beta = self.batch("Beta4978")
        gamma = self.batch("Gamma4978")
        self.batch("Quiet4978")
        self.store.add_label(alpha, "extra4978", "Lead4978")
        self.store.rename_label(alpha, "negative", "neutral4978", "Lead4978")
        self.store.remove_label(alpha, "extra4978", "Lead4978")
        self.store.add_label(beta, "maybe4978", "Lead4978")
        self.store.add_label(gamma, "other4978", "Lead4978")
        self.store.rename_label(gamma, "positive", "yes4978", "Lead4978")

        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median label-change decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(rows[0][-2], "median_label_change_decisions_per_batch")
        self.assertTrue(all(row[-2] == "2.00" for row in rows[1:]))
        self.assertEqual(rows[0][-1], "median_all_label_change_decisions_per_actor")
        self.assertTrue(all(row[-1] == "6.00" for row in rows[1:]))

        delta = self.batch("Delta4978")
        self.store.add_label(delta, "one4978", "Lead4978")
        self.store.add_label(delta, "two4978", "Lead4978")
        self.store.rename_label(delta, "positive", "yes4978", "Lead4978")
        self.store.remove_label(delta, "one4978", "Lead4978")
        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median label-change decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertTrue(all(row[-2] == "2.50" for row in rows[1:]))
        self.assertTrue(all(row[-1] == "10.00" for row in rows[1:]))

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_label_change_decisions_per_batch([]))
        self.assertEqual(median_label_change_decisions_per_batch_text([]), "undefined")
        entries = [
            {
                "kind": "label_added",
                "batch_name": name,
                "detail": "",
                "actor": "",
                "created_at": "",
            }
            for name in ("A", "A", "B", "C", "C", "C")
        ]
        self.assertEqual(median_label_change_decisions_per_batch(entries), Fraction(2))


if __name__ == "__main__":
    unittest.main()
