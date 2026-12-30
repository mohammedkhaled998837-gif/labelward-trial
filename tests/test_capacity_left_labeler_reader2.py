"""Capacity forecast for a labeler who left, by hand first.

Real workday: Omar has 6 pending tasks, then leaves the team
mid-batch. His 6 tasks stay visible as remaining work, but no
daily rate can make a departed labeler finish them, so the
forecast refuses by name instead of printing a batch finish
that assumes he works 2/day for 3 days. After he is recorded
active again, the same rate forecasts by hand: ceil(6/2) = 3
calendar days from 2026-12-31, finishing 2027-01-02.
"""

import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class CapacityLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        payload = json.dumps(
            [
                {
                    "id": f"C{no:02d}",
                    "data": {"text": f"capacity message {no}"},
                    "annotations": [],
                    "predictions": [],
                }
                for no in range(1, 7)
            ]
        ).encode()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "capacity-left-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "capacity.json",
            payload,
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.omar, _ = self.store.add_labeler("Omar", joined_date="2026-12-01")
        self.store.assign_batch(self.batch_id, [self.omar["id"]], 0)

    def tearDown(self) -> None:
        self.day.close()

    def test_left_labeler_forecast_refused_until_active_again(self) -> None:
        self.store.mark_labeler_left(
            self.omar["id"], "moved to another team", "Lead", "2026-12-30"
        )
        remaining = self.store.capacity_remaining(self.batch_id)
        self.assertEqual(remaining["total_remaining"], 6)
        with self.assertRaisesRegex(StoreError, "Omar.*left.*6"):
            self.store.capacity_forecast(
                self.batch_id, "2026-12-31", {self.omar["id"]: "2"}
            )
        self.store.reactivate_labeler(self.omar["id"], "returned", "Lead")
        forecast = self.store.capacity_forecast(
            self.batch_id, "2026-12-31", {self.omar["id"]: "2"}
        )
        self.assertEqual(forecast["days"], 3)
        self.assertEqual(forecast["finish"], "2027-01-02")
        self.assertEqual(forecast["bottleneck"], ["Omar"])


if __name__ == "__main__":
    unittest.main()
