"""Median delivery versions per batch beside the register.

Hand-calculated first: Alpha5093 is delivered, then its one final
is corrected twice, freezing versions 1, 2 and 3 (3 versions).
Beta5093 is delivered once (1 version). Gamma5093 is delivered
and corrected once (2 versions). Quiet5093 is never delivered and
stays outside the median rather than being invented as a zero.
Counts 3, 1, 2 sort to 1/2/3, so the median is 2.00 beside
Versions 6, on the printed register and on every CSV row.
Delta5093, delivered and corrected three times (4 versions),
makes the counts 1/2/3/4, so the even median is (2+3)/2 = 2.50
beside Versions 10. Delivered files: the first delivery is one
CSV file; the first correction also freezes the baseline version
as CSV, report and report JSON and adds the same three files for
the new version, and each later correction adds three files, so
Alpha5093 carries 9 files, Beta5093 1 and Gamma5093 6 (16 rows),
and Delta5093 adds 12 more (28 rows). An empty register is
undefined, never zero,
with a header-only CSV carrying the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.pages.all_deliveries_print import (
    median_delivery_versions_per_batch,
)
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, items, make_batch, submit

LABELS = ["positive", "negative", "neutral"]


class DeliveryVersionsMedian5093Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara5093")
        omar, _ = self.store.add_labeler("Omar5093")
        self.labelers = [sara["id"], omar["id"]]

    def tearDown(self) -> None:
        self.day.close()

    def delivered_batch(self, name: str, corrections: int) -> int:
        store = self.store
        batch = make_batch(store, name, 1)
        store.assign_batch(batch, self.labelers, 1)
        submit(
            store,
            batch,
            {("1", "Sara5093"): "positive", ("1", "Omar5093"): "positive"},
        )
        exporters.make_delivery(store, batch, "csv", created_by="Lead5093")
        item_id = items(store, batch)["1"]["id"]
        label = "negative"
        for step in range(corrections):
            exporters.correct_final(
                store,
                item_id,
                ann(label),
                f"Correction {step + 1} for {name}.",
                "Checked again.",
                "Lead5093",
            )
            label = "positive" if label == "negative" else "negative"
        return int(batch)

    def test_median_delivery_versions_per_batch(self) -> None:
        alpha = self.delivered_batch("Alpha5093", 2)
        beta = self.delivered_batch("Beta5093", 0)
        gamma = self.delivered_batch("Gamma5093", 1)
        quiet = make_batch(self.store, "Quiet5093", 1)
        self.assertEqual(len(self.store.list_delivery_versions(alpha)), 3)
        self.assertEqual(len(self.store.list_delivery_versions(beta)), 1)
        self.assertEqual(len(self.store.list_delivery_versions(gamma)), 2)
        self.assertEqual(len(self.store.list_delivery_versions(quiet)), 0)

        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 6", sheet)
        self.assertIn("Median delivery versions per batch: 2.00", sheet)

        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-2], "median_delivery_versions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_delivery_versions_per_creator")
        self.assertEqual(len(rows), 17)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 16)
        # One named creator froze all six versions by hand.
        self.assertEqual([row[-1] for row in rows[1:]], ["6.00"] * 16)

        delta = self.delivered_batch("Delta5093", 3)
        self.assertEqual(len(self.store.list_delivery_versions(delta)), 4)
        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 10", sheet)
        self.assertIn("Median delivery versions per batch: 2.50", sheet)
        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 29)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 28)
        self.assertEqual([row[-1] for row in rows[1:]], ["10.00"] * 28)

    def test_empty_register_undefined(self) -> None:
        status, sheet = self.day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 0", sheet)
        self.assertIn("Median delivery versions per batch: undefined", sheet)
        status, raw = self.day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_delivery_versions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_delivery_versions_per_creator")

    def test_median_helper(self) -> None:
        self.assertIsNone(median_delivery_versions_per_batch([]))
        self.assertEqual(median_delivery_versions_per_batch([("A", 5)]), Fraction(5))
        self.assertEqual(
            median_delivery_versions_per_batch(
                [("A", 7), ("B", 1), ("C", 7), ("D", 12)]
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_delivery_versions_per_batch([("A", 3), ("B", 4)]),
            Fraction(7, 2),
        )


if __name__ == "__main__":
    unittest.main()
