"""Median delivery versions per creator across batches.

Hand-calculated first: Lead5317 delivers Alpha5317 and corrects
its one final twice, freezing 3 versions recorded to Lead5317.
Dana5317 delivers Beta5317 once (1 version). Mona5317 delivers
Gamma5317 and corrects it once (2 versions). Creator counts
3, 1, 2 sort to 1/2/3, so the median is 2.00 beside Versions 6
on the printed register and every CSV row. Karl5317 delivers
Delta5317 and corrects it three times (4 versions), making the
counts 1/2/3/4, so the even median is (2+3)/2 = 2.50 beside
Versions 10. Delivered files follow the same freezing pattern
as the per-batch median register: 16 CSV rows first, then 28.
A version with no recorded creator, or a blank one, stays
outside the median; an empty register is undefined, never
zero, with a header-only CSV carrying the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.pages.all_deliveries_print import (
    median_all_delivery_versions_per_creator,
)
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, items, make_batch, submit


class AllDeliveryVersionsMedianCreator5317Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara5317")
        omar, _ = self.store.add_labeler("Omar5317")
        self.labelers = [sara["id"], omar["id"]]

    def tearDown(self) -> None:
        self.day.close()

    def delivered_batch(self, name: str, creator: str, corrections: int) -> int:
        store = self.store
        batch = make_batch(store, name, 1)
        store.assign_batch(batch, self.labelers, 1)
        submit(
            store,
            batch,
            {("1", "Sara5317"): "positive", ("1", "Omar5317"): "positive"},
        )
        exporters.make_delivery(store, batch, "csv", created_by=creator)
        item_id = items(store, batch)["1"]["id"]
        label = "negative"
        for step in range(corrections):
            exporters.correct_final(
                store,
                item_id,
                ann(label),
                f"Correction {step + 1} for {name}.",
                "Checked again.",
                creator,
            )
            label = "positive" if label == "negative" else "negative"
        return int(batch)

    def test_median_versions_per_creator(self) -> None:
        alpha = self.delivered_batch("Alpha5317", "Lead5317", 2)
        beta = self.delivered_batch("Beta5317", "Dana5317", 0)
        gamma = self.delivered_batch("Gamma5317", "Mona5317", 1)
        self.assertEqual(len(self.store.list_delivery_versions(alpha)), 3)
        self.assertEqual(len(self.store.list_delivery_versions(beta)), 1)
        self.assertEqual(len(self.store.list_delivery_versions(gamma)), 2)

        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 6", sheet)
        self.assertIn("Median delivery versions per creator: 2.00", sheet)
        self.assertIn("NIST/SEMATECH e-Handbook 1.3.5.1", sheet)

        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0][-2:],
            [
                "median_delivery_versions_per_batch",
                "median_all_delivery_versions_per_creator",
            ],
        )
        self.assertEqual(len(rows), 17)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 16)

        delta = self.delivered_batch("Delta5317", "Karl5317", 3)
        self.assertEqual(len(self.store.list_delivery_versions(delta)), 4)
        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 10", sheet)
        self.assertIn("Median delivery versions per creator: 2.50", sheet)
        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 29)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 28)

    def test_empty_register_undefined(self) -> None:
        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 0", sheet)
        self.assertIn("Median delivery versions per creator: undefined", sheet)
        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 18)
        self.assertEqual(rows[0][-1], "median_all_delivery_versions_per_creator")

    def test_median_helper(self) -> None:
        creators = (
            ["A5317"] * 7
            + ["B5317"]
            + ["C5317"] * 7
            + ["D5317"] * 12
            + [None, "", "  "]
        )
        self.assertEqual(
            median_all_delivery_versions_per_creator(creators), Fraction(7)
        )
        self.assertEqual(
            median_all_delivery_versions_per_creator(["A5317"] * 3 + ["B5317"] * 4),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_all_delivery_versions_per_creator([" A5317 ", "A5317"]),
            Fraction(2),
        )
        self.assertIsNone(median_all_delivery_versions_per_creator([]))
        self.assertIsNone(median_all_delivery_versions_per_creator([None, "", "  "]))


if __name__ == "__main__":
    unittest.main()
