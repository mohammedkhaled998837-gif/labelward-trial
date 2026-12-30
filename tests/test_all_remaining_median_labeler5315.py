"""Median remaining work per labeler across batches (sheet 5315).

Hand-calculated first: Alpha5315 carries 2 remaining in One5315
and 1 in Two5315, total 3; Beta5315 carries 1 in Two5315;
Gamma5315 carries 2 in One5315. Sorted 1/2/3, the median is
2.00 beside Remaining 6, while the per-batch median over batch
remaining 4 and 2 is 3.00. Quiet5315 has no remaining work and
stays out rather than counting as zero. Adding Delta5315 with
4 remaining in Three5315 makes counts 1/2/3/4 and the median
(2 + 3) / 2 = 2.50 beside Remaining 10. No labeler with
remaining work is undefined, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_remaining_work_print import (
    median_all_remaining_per_labeler,
    median_all_remaining_per_labeler_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class AllRemainingMedianLabeler5315Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, count: int) -> int:
        lines = ["id,text"] + [f"t-{n},task {n}" for n in range(1, count + 1)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _labeler(self, name: str) -> int:
        labeler, _ = self.store.add_labeler(name)
        return int(labeler["id"])

    def test_median_all_remaining_per_labeler(self) -> None:
        self.assertIsNone(median_all_remaining_per_labeler([]))
        self.assertEqual(median_all_remaining_per_labeler_text({}), "undefined")
        self.assertEqual(
            median_all_remaining_per_labeler([(1, 3), (2, 1), (3, 2)]),
            Fraction(2),
        )
        self.assertEqual(
            median_all_remaining_per_labeler([(1, 3), (2, 1), (3, 2), (4, 4)]),
            Fraction(5, 2),
        )
        self.assertEqual(
            median_all_remaining_per_labeler_text({1: 7, 2: 1, 3: 7, 4: 12}),
            "7.00",
        )

        day = self.day
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining across batches per labeler: undefined", sheet)
        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            rows[0][-2:],
            [
                "median_remaining_per_batch",
                "median_all_remaining_per_labeler",
            ],
        )
        self.assertEqual(len(rows[0]), 10)

        one = self._batch("One5315", 4)
        two = self._batch("Two5315", 2)
        alpha = self._labeler("Alpha5315")
        beta = self._labeler("Beta5315")
        gamma = self._labeler("Gamma5315")
        self._labeler("Quiet5315")
        self.store.assign_batch(one, [alpha, gamma], 0)
        self.store.assign_batch(two, [alpha, beta], 0)

        status, page = day.get(f"/batch/{one}/capacity")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per batch: 3.00", page)
        self.assertIn("Median remaining across batches per labeler: 2.00", page)

        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Batches 2 · Remaining 6", sheet)
        self.assertIn("Median remaining per batch: 3.00", sheet)
        self.assertIn("Median remaining across batches per labeler: 2.00", sheet)

        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual({row[-2] for row in rows[1:]}, {"3.00"})
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})

        three = self._batch("Three5315", 4)
        delta = self._labeler("Delta5315")
        self.store.assign_batch(three, [delta], 0)

        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Batches 3 · Remaining 10", sheet)
        self.assertIn("Median remaining across batches per labeler: 2.50", sheet)
        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 5)
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.50"})


if __name__ == "__main__":
    unittest.main()
