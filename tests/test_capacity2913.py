"""Batch completion forecast, hand-calculated first (sheet 2913).

37 tasks assigned with no overlap: Sara 19, Omar 18.
Sara submits 4 -> remaining 15; Omar submits 6 -> remaining 12.
Leader-entered rates: Sara 7/day -> ceil(15/7) = 3 calendar days;
Omar 6/day -> ceil(12/6) = 2 calendar days.
Start 2027-01-04: Sara finishes 2027-01-06, Omar 2027-01-05,
batch finish 2027-01-06, total remaining 27.
No rate is invented: a missing or zero rate refuses by name.
"""

import csv
import io
import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


def plain_file(count: int) -> bytes:
    return json.dumps(
        [
            {
                "id": f"C{no:02d}",
                "data": {"text": f"capacity message {no}"},
                "annotations": [],
                "predictions": [],
            }
            for no in range(1, count + 1)
        ]
    ).encode()


class CapacityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "capacity-batch",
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
            plain_file(37),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 0)
        for labeler, done in ((self.sara, 4), (self.omar, 6)):
            pending = [
                a
                for a in self.store.assignments_for_labeler(labeler["id"])
                if a["status"] == "pending"
            ]
            for assignment in pending[:done]:
                self.store.submit(assignment["id"], [{"label": "positive"}])

    def tearDown(self) -> None:
        self.day.close()

    def test_remaining_counts(self) -> None:
        report = self.store.capacity_remaining(self.batch_id)
        rows = {r["labeler_name"]: r for r in report["rows"]}
        self.assertEqual(rows["Sara"]["remaining"], 15)
        self.assertEqual(rows["Omar"]["remaining"], 12)
        self.assertEqual(report["total_remaining"], 27)
        self.assertEqual(report["unassigned"], 0)

    def test_forecast_screen_and_export(self) -> None:
        # No declared inputs: screen asks, export refuses.
        status, page = self.day.get(f"/batch/{self.batch_id}/capacity")
        self.assertEqual(status, 200)
        self.assertIn("daily rate", page.lower())
        self.assertNotIn("2027-01-06", page)
        status, _ = self.day.get(f"/batch/{self.batch_id}/capacity.csv")
        self.assertEqual(status, 400)

        query = f"start=2027-01-04&rate_{self.sara['id']}=7&rate_{self.omar['id']}=6"
        status, page = self.day.get(f"/batch/{self.batch_id}/capacity?{query}")
        self.assertEqual(status, 200)
        for text in ("Sara", "15", "2027-01-06", "Omar", "12", "2027-01-05", "27"):
            self.assertIn(text, page)
        status, csv_text = self.day.get(f"/batch/{self.batch_id}/capacity.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Sara", "15", "0", "15", "7", "3", "2027-01-06"], rows)
        self.assertIn(["Omar", "12", "0", "12", "6", "2", "2027-01-05"], rows)
        self.assertIn(["Batch finish", "", "", "27", "", "3", "2027-01-06"], rows)

    def test_missing_or_zero_rate_refused_by_name(self) -> None:
        with self.assertRaisesRegex(StoreError, "Omar"):
            self.store.capacity_forecast(
                self.batch_id, "2027-01-04", {self.sara["id"]: "7"}
            )
        with self.assertRaisesRegex(StoreError, "Sara"):
            self.store.capacity_forecast(
                self.batch_id,
                "2027-01-04",
                {self.sara["id"]: "0", self.omar["id"]: "6"},
            )
        with self.assertRaisesRegex(StoreError, "Sara"):
            self.store.capacity_forecast(
                self.batch_id,
                "2027-01-04",
                {self.sara["id"]: "0.000000001", self.omar["id"]: "6"},
            )
        with self.assertRaisesRegex(StoreError, "start date"):
            self.store.capacity_forecast(
                self.batch_id,
                "",
                {self.sara["id"]: "7", self.omar["id"]: "6"},
            )


if __name__ == "__main__":
    unittest.main()
