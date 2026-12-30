"""Median quality-bar decisions per batch beside the register.

Hand-calculated first: Alpha5023 records 3 quality-bar decisions
(set, set, cleared), Beta5023 records 1 (set), Gamma5023 records
2 (set, cleared), and a quiet batch records none and stays out.
Counts sorted 1/2/3, so the median is 2.00 beside Decisions 6 on
the printable register and every CSV row. Adding Delta5023 with
4 decisions makes counts 1/2/3/4, median (2+3)/2 = 2.50 beside
Decisions 10. Empty is undefined, never 0.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.all_quality_bar_decisions_print import (
    median_quality_bar_decisions_per_batch,
    median_quality_bar_decisions_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityBarMedianDecisionsTest(unittest.TestCase):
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
            if i % 2:
                self.store.clear_quality_bar(batch_id, "Lead5023")
            else:
                self.store.set_quality_bar(batch_id, "80", "Lead5023")
        return batch_id

    def test_median_beside_register(self) -> None:
        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median quality-bar decisions per batch: undefined", sheet)
        status, raw = self.day.get("/quality-bar-decisions.csv")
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
                    "median_quality_bar_decisions_per_batch",
                    "median_all_quality_bar_decisions_per_actor",
                ]
            ],
        )

        self.batch("Alpha5023", 3)
        self.batch("Beta5023", 1)
        self.batch("Gamma5023", 2)
        self.batch("Quiet5023", 0)

        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6 = Set 4 + Cleared 2", sheet)
        self.assertIn("Median quality-bar decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-2], "median_quality_bar_decisions_per_batch")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual(rows[0][-1], "median_all_quality_bar_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["6.00"] * 6)

        self.batch("Delta5023", 4)
        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median quality-bar decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["10.00"] * 10)

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_quality_bar_decisions_per_batch([]))
        self.assertEqual(median_quality_bar_decisions_per_batch_text([]), "undefined")


if __name__ == "__main__":
    unittest.main()
