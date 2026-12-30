"""Median gold decisions per batch beside the register.

Hand-calculated first: Alpha5005 records 3 gold decisions,
Beta5005 records 1, Gamma5005 records 2, and a quiet batch
records none and stays out. Counts sorted 1/2/3, so the median
is 2.00 beside Decisions 6 on the printable register and every
CSV row. Adding Delta5005 with 4 decisions makes counts
1/2/3/4, median (2+3)/2 = 2.50. Empty is undefined, never 0.
Every decision is by Lead5005 alone, so the per-actor median
is the single count: 6.00, then 10.00 after Delta5005.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_gold_decisions_print import (
    median_gold_decisions_per_batch,
    median_gold_decisions_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GoldMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        for i in range(decisions):
            self.store.add_gold_task(
                batch_id, f"g-{name}-{i}", "one", "positive", "Lead5005"
            )
        return batch_id

    def test_median_beside_register(self) -> None:
        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median gold decisions per batch: undefined", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_gold_decisions_per_batch",
                    "median_all_gold_decisions_per_actor",
                ]
            ],
        )

        self.batch("Alpha5005", 3)
        self.batch("Beta5005", 1)
        self.batch("Gamma5005", 2)
        self.batch("Quiet5005", 0)

        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median gold decisions per batch: 2.00", sheet)
        self.assertIn("Median gold decisions per actor across batches: 6.00", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[6] for row in rows[1:]], ["6.00"] * 6)

        self.batch("Delta5005", 4)
        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median gold decisions per batch: 2.50", sheet)
        self.assertIn("Median gold decisions per actor across batches: 10.00", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[5] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[6] for row in rows[1:]], ["10.00"] * 10)

    def test_median_unit(self) -> None:
        self.assertIsNone(median_gold_decisions_per_batch([]))
        self.assertEqual(median_gold_decisions_per_batch_text([]), "undefined")
        entries = [{"batch_name": name} for name in ("a", "a", "b")]
        self.assertEqual(median_gold_decisions_per_batch(entries), Fraction(3, 2))


if __name__ == "__main__":
    unittest.main()
