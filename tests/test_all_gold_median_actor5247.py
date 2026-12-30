"""Median gold decisions per actor across batches, beside the
per-batch median in the printable register and every CSV row.

Hand-calculated first: Alpha5247 records 3 gold decisions by
Alpha5247, 1 by Beta5247 and 2 by Gamma5247 across two batches;
counts sorted 1/2/3, so the median is 2.00 beside Decisions 6.
Adding Delta5247 with 4 decisions makes counts 1/2/3/4, median
(2+3)/2 = 2.50 beside Decisions 10. Empty is undefined, CSV
header only, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_gold_decisions_print import (
    median_all_gold_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllGoldMedianActorTest(unittest.TestCase):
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

    def test_median_per_actor_across_batches(self) -> None:
        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median gold decisions per actor across batches: undefined",
            sheet,
        )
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

        first = self.batch("First5247")
        second = self.batch("Second5247")
        for index in range(3):
            self.store.add_gold_task(
                first, f"a-{index}", "one", "positive", "Alpha5247"
            )
        self.store.add_gold_task(second, "b-0", "one", "positive", "Beta5247")
        for index in range(2):
            self.store.add_gold_task(
                second, f"g-{index}", "one", "positive", "Gamma5247"
            )

        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median gold decisions per actor across batches: 2.00", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        for index in range(4):
            self.store.add_gold_task(
                first, f"d-{index}", "one", "positive", "Delta5247"
            )
        status, sheet = self.day.get("/gold-decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median gold decisions per actor across batches: 2.50", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        entries = [entry("A")] * 3 + [entry("B")] + [entry("C")] * 2
        entries += [entry(None), entry(""), entry("  ")]
        self.assertEqual(
            median_all_gold_decisions_per_actor(entries),
            Fraction(2),
        )
        self.assertIsNone(median_all_gold_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_all_gold_decisions_per_actor([]))
