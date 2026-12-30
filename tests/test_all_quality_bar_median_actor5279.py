"""Median quality-bar decisions per actor across batches.

Hand-calculated first: Lead5279 records 3 quality-bar decisions
across two batches (set, cleared, set), Dana5279 records 2, and
Mona5279 records 1. Counts sorted 1/2/3, so the median is 2.00
beside Decisions 6 on the printable register and every CSV row.
Adding Delta5279 with 4 decisions makes counts 1/2/3/4, median
(2+3)/2 = 2.50 beside Decisions 10. Empty is undefined, never 0,
and a decision with no recorded actor stays outside.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_quality_bar_decisions_print import (
    median_all_quality_bar_decisions_per_actor,
    median_all_quality_bar_decisions_per_actor_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllQualityBarMedianActorTest(unittest.TestCase):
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

    def test_median_beside_register(self) -> None:
        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median quality-bar decisions per actor across batches: undefined",
            sheet,
        )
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

        alpha = self.batch("Alpha5279")
        beta = self.batch("Beta5279")
        self.store.set_quality_bar(alpha, "80", "Lead5279")
        self.store.clear_quality_bar(alpha, "Lead5279")
        self.store.set_quality_bar(beta, "75", "Lead5279")
        self.store.set_quality_bar(alpha, "85", "Dana5279")
        self.store.clear_quality_bar(beta, "Dana5279")
        self.store.set_quality_bar(beta, "70", "Mona5279")

        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median quality-bar decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-1], "median_all_quality_bar_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        for i in range(4):
            if i % 2:
                self.store.clear_quality_bar(alpha, "Delta5279")
            else:
                self.store.set_quality_bar(alpha, "80", "Delta5279")
        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median quality-bar decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_median_unit_edges(self) -> None:
        def entry(actor: str) -> dict[str, str]:
            return {
                "batch_name": "B",
                "action": "set",
                "detail": "",
                "actor": actor,
                "created_at": "",
            }

        self.assertIsNone(median_all_quality_bar_decisions_per_actor([]))
        self.assertEqual(
            median_all_quality_bar_decisions_per_actor_text([]), "undefined"
        )
        entries = [entry("A")] * 7 + [entry("B")] + [entry("C")] * 7
        entries += [entry("D")] * 12 + [entry("")] * 3 + [entry("  ")] * 2
        self.assertEqual(
            median_all_quality_bar_decisions_per_actor(entries), Fraction(7)
        )
        self.assertEqual(
            median_all_quality_bar_decisions_per_actor(
                [entry("A")] * 2 + [entry("B")] * 9 + [entry("C")] * 4
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_all_quality_bar_decisions_per_actor(
                [entry("A")] * 3 + [entry("B")] * 4
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_all_quality_bar_decisions_per_actor([entry("A")] * 5),
            Fraction(5),
        )
        self.assertIsNone(
            median_all_quality_bar_decisions_per_actor([entry(""), entry(" ")])
        )


if __name__ == "__main__":
    unittest.main()
