"""Median name swaps per recorded actor beside the register.

Hand first: Lead5063 swaps 3 times, Sara5063 once, Mona5063
twice, one swap with no actor recorded outside the median;
actor counts sorted 1/2/3 median 2.00 beside Name swaps 7.
Omar5063 swapping 4 times makes sorted 1/2/3/4 median 2.50
beside Name swaps 11. Empty undefined, CSV header only with
the new last column.
"""

import csv
import io
import unittest

from labelward.pages.name_swaps_print import median_name_swaps_per_actor
from tests.http_helper import HttpDay


class NameSwapsMedian5063Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.first, _ = self.store.add_labeler("First5063")
        self.second, _ = self.store.add_labeler("Second5063")

    def tearDown(self) -> None:
        self.day.close()

    def swaps(self, actor: str | None, count: int) -> None:
        for _ in range(count):
            self.store.swap_labeler_names(self.first["id"], self.second["id"], actor)

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_name_swaps_per_actor([]))
        status, sheet = self.day.get("/labelers/name-swaps/print")
        self.assertEqual(status, 200)
        self.assertIn("Median name swaps per recorded actor: undefined", sheet)
        status, raw = self.day.get("/labelers/name-swaps.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["swap", "actor", "detail", "created_at", "median_name_swaps_per_actor"]],
        )

        self.swaps("Lead5063", 3)
        self.swaps("Sara5063", 1)
        self.swaps("Mona5063", 2)
        self.swaps(None, 1)
        status, sheet = self.day.get("/labelers/name-swaps/print")
        self.assertEqual(status, 200)
        self.assertIn("Name swaps 7", sheet)
        self.assertIn("Recorded actors 3", sheet)
        self.assertIn("Median name swaps per recorded actor: 2.00", sheet)
        status, raw = self.day.get("/labelers/name-swaps.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 8)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 7)

        self.swaps("Omar5063", 4)
        status, sheet = self.day.get("/labelers/name-swaps/print")
        self.assertIn("Name swaps 11", sheet)
        self.assertIn("Median name swaps per recorded actor: 2.50", sheet)
        status, raw = self.day.get("/labelers/name-swaps.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 11)


if __name__ == "__main__":
    unittest.main()
