"""Median archive decisions per actor across batches, beside the
per-batch median in the printable register and every CSV row.

Hand-calculated first: Alpha5273 records 3 archive decisions,
Beta5273 1 and Gamma5273 2 across two finished batches; counts
sorted 1/2/3, so the median is 2.00 beside Decisions 6. Adding
Delta5273 with 4 decisions makes counts 1/2/3/4, median
(2+3)/2 = 2.50 beside Decisions 10. Empty is undefined, CSV
header only, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_batch_archive_decisions_print import (
    median_all_archive_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllArchiveMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def finished_batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        item = self.store.list_items(batch_id)[0]
        self.store.exclude_item(item["id"], "out of scope", "Setup5273")
        return batch_id

    def test_median_per_actor_across_batches(self) -> None:
        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median archive decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/batch-archive-decisions.csv")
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
                    "median_decisions_per_batch",
                    "median_all_archive_decisions_per_actor",
                ]
            ],
        )

        first = self.finished_batch("First5273")
        second = self.finished_batch("Second5273")
        self.store.archive_batch(first, "Alpha5273", "done")
        self.store.restore_batch(first, "Alpha5273", "follow-up")
        self.store.archive_batch(first, "Alpha5273", "closed")
        self.store.archive_batch(second, "Beta5273", "done")
        self.store.restore_batch(second, "Gamma5273", "follow-up")
        self.store.archive_batch(second, "Gamma5273", "closed")

        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median archive decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/batch-archive-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        self.store.restore_batch(first, "Delta5273", "check")
        self.store.archive_batch(first, "Delta5273", "closed")
        self.store.restore_batch(second, "Delta5273", "check")
        self.store.archive_batch(second, "Delta5273", "closed")
        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median archive decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/batch-archive-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        entries = [entry("A")] * 3 + [entry("B")] + [entry("C")] * 2
        entries += [entry(None), entry(""), entry("  ")]
        self.assertEqual(
            median_all_archive_decisions_per_actor(entries),
            Fraction(2),
        )
        self.assertIsNone(median_all_archive_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_all_archive_decisions_per_actor([]))


if __name__ == "__main__":
    unittest.main()
