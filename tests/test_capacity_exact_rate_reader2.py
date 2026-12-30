"""Capacity forecast days from the typed rate, by hand first.

21 tasks remain for one labeler. The leader types a daily rate
of 0.35 tasks/day: 21 / 0.35 = 2100 / 35 = 60 exactly, so the
forecast is 60 calendar days, not 61. Starting 2027-01-04, day
60 is 2027-01-04 plus 59 days: 27 days reach 2027-01-31, 28
more reach 2027-02-28 (55), and 4 more reach 2027-03-04 (59).
A rate so small the finish is past a writable date still
refuses by name instead of crashing.
"""

import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class CapacityExactRateTest(unittest.TestCase):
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
                for no in range(1, 22)
            ]
        ).encode()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "capacity-exact-batch",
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
        self.sara, _ = self.store.add_labeler("Sara")
        self.store.assign_batch(self.batch_id, [self.sara["id"]], 0)

    def tearDown(self) -> None:
        self.day.close()

    def test_exact_rate_days_and_finish(self) -> None:
        forecast = self.store.capacity_forecast(
            self.batch_id, "2027-01-04", {self.sara["id"]: "0.35"}
        )
        self.assertEqual(forecast["rows"][0]["remaining"], 21)
        self.assertEqual(forecast["rows"][0]["days"], 60)
        self.assertEqual(forecast["rows"][0]["finish"], "2027-03-04")
        self.assertEqual(forecast["days"], 60)
        self.assertEqual(forecast["finish"], "2027-03-04")

    def test_tiny_rate_refuses_by_name(self) -> None:
        with self.assertRaisesRegex(StoreError, "Sara"):
            self.store.capacity_forecast(
                self.batch_id, "2027-01-04", {self.sara["id"]: "1e-999999"}
            )


if __name__ == "__main__":
    unittest.main()
