"""Median remaining tasks per labeler, hand-calculated first (4968).

Sara has 15 tasks remaining and Omar has 12, beside 27 total
remaining. Sorted 12, 15, the median remaining per labeler with
remaining work, every such labeler weighted equally, is
(12 + 15) / 2 = 13.50 tasks -- distinct from the median labeler
days of 3.50 at the declared rates Sara 15/day and Omar 2/day.
When Omar's work is all submitted, Sara alone remains and the
median is her true 15.00. With no assigned work remaining the
median is undefined, never zero, and no typical remaining count
is invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from tests.test_capacity2913 import CapacityTest


class CapacityMedianRemainingTest(CapacityTest):
    def test_median_remaining_screen_print_csv(self) -> None:
        forecast = self.store.capacity_forecast(
            self.batch_id,
            "2027-01-04",
            {self.sara["id"]: "15", self.omar["id"]: "2"},
        )
        self.assertEqual(forecast["median_remaining"], Decimal("13.50"))
        self.assertEqual(forecast["median_days"], Decimal("3.50"))
        self.assertEqual(forecast["total_remaining"], 27)

        query = f"start=2027-01-04&rate_{self.sara['id']}=15&rate_{self.omar['id']}=2"
        for path in (
            f"/batch/{self.batch_id}/capacity?{query}",
            f"/batch/{self.batch_id}/capacity/print?{query}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Median remaining per labeler: 13.50", page)
            self.assertIn("weighted equally", " ".join(page.split()))

        status, csv_text = self.day.get(f"/batch/{self.batch_id}/capacity.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Median remaining per labeler", "13.50"], rows)
        self.assertIn(["Median labeler days", "3.50"], rows)

    def test_single_labeler_median_is_true_remaining(self) -> None:
        for assignment in self.store.assignments_for_labeler(self.omar["id"]):
            if assignment["status"] == "pending":
                self.store.submit(assignment["id"], [{"label": "positive"}])

        forecast = self.store.capacity_forecast(
            self.batch_id, "2027-01-04", {self.sara["id"]: "15"}
        )
        self.assertEqual(forecast["median_remaining"], Decimal("15.00"))

    def test_no_remaining_work_median_undefined(self) -> None:
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["status"] == "pending":
                    self.store.submit(assignment["id"], [{"label": "positive"}])

        forecast = self.store.capacity_forecast(self.batch_id, "2027-01-04", {})
        self.assertIsNone(forecast["median_remaining"])

        status, page = self.day.get(f"/batch/{self.batch_id}/capacity?start=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per labeler: undefined", page)

        status, csv_text = self.day.get(
            f"/batch/{self.batch_id}/capacity.csv?start=2027-01-04"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Median remaining per labeler", ""], rows)


if __name__ == "__main__":
    unittest.main()
