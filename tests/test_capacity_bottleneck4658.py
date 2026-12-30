"""Who determines the batch finish, hand-calculated (sheet 4658).

Sara remaining 15 at 7/day -> ceil(15/7) = 3 days; Omar remaining
12 at 6/day -> 2 days; start 2027-01-04, batch finish 2027-01-06,
determined by Sara alone. Rates Sara 5 and Omar 4 both give 3
days, so both are named. No remaining work names nobody.
"""

import csv
import io
import unittest

from tests.test_capacity2913 import CapacityTest


class CapacityBottleneckTest(CapacityTest):
    def test_bottleneck_named_screen_print_csv(self) -> None:
        query = f"start=2027-01-04&rate_{self.sara['id']}=7&rate_{self.omar['id']}=6"
        status, page = self.day.get(f"/batch/{self.batch_id}/capacity?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Finish determined by: Sara", page)
        self.assertNotIn("Finish determined by: Sara, Omar", page)
        status, page = self.day.get(f"/batch/{self.batch_id}/capacity/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Finish determined by: Sara", page)
        status, csv_text = self.day.get(f"/batch/{self.batch_id}/capacity.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Finish determined by", "Sara"], rows)

    def test_tie_names_both(self) -> None:
        forecast = self.store.capacity_forecast(
            self.batch_id,
            "2027-01-04",
            {self.sara["id"]: "5", self.omar["id"]: "4"},
        )
        self.assertEqual(forecast["days"], 3)
        self.assertEqual(forecast["bottleneck"], ["Omar", "Sara"])


if __name__ == "__main__":
    unittest.main()
