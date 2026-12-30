"""Median labeler forecast days, hand-calculated first (sheet 4768).

Sara has 15 tasks remaining and Omar has 12. At the leader-declared
rates Sara 15/day and Omar 2/day, their forecast days are
ceil(15 / 15) = 1 and ceil(12 / 2) = 6. The median labeler days,
with every labeler weighted equally, is (1 + 6) / 2 = 3.50 days,
beside the 6-day batch finish determined by Omar. With no assigned
work remaining the median is undefined, never zero.
"""

import csv
import io
import unittest
from decimal import Decimal

from tests.test_capacity2913 import CapacityTest


class CapacityMedianDaysTest(CapacityTest):
    def test_median_days_screen_print_csv(self) -> None:
        forecast = self.store.capacity_forecast(
            self.batch_id,
            "2027-01-04",
            {self.sara["id"]: "15", self.omar["id"]: "2"},
        )
        self.assertEqual(forecast["median_days"], Decimal("3.50"))
        self.assertEqual(forecast["days"], 6)
        self.assertEqual(forecast["bottleneck"], ["Omar"])

        query = f"start=2027-01-04&rate_{self.sara['id']}=15&rate_{self.omar['id']}=2"
        for path in (
            f"/batch/{self.batch_id}/capacity?{query}",
            f"/batch/{self.batch_id}/capacity/print?{query}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Median labeler days: 3.50", page)
            self.assertIn("weighted equally", " ".join(page.split()))

        status, csv_text = self.day.get(f"/batch/{self.batch_id}/capacity.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Median labeler days", "3.50"], rows)

    def test_no_remaining_work_median_undefined(self) -> None:
        for labeler in (self.sara, self.omar):
            pending = [
                assignment
                for assignment in self.store.assignments_for_labeler(labeler["id"])
                if assignment["status"] == "pending"
            ]
            for assignment in pending:
                self.store.submit(assignment["id"], [{"label": "positive"}])

        forecast = self.store.capacity_forecast(self.batch_id, "2027-01-04", {})
        self.assertIsNone(forecast["median_days"])

        status, page = self.day.get(f"/batch/{self.batch_id}/capacity?start=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Median labeler days: undefined", page)

        status, csv_text = self.day.get(
            f"/batch/{self.batch_id}/capacity.csv?start=2027-01-04"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Median labeler days", ""], rows)


if __name__ == "__main__":
    unittest.main()
