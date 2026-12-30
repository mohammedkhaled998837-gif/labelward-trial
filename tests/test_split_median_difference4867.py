"""Median absolute split-share difference, hand first (4867).

20 finals: positive 10, negative 6, neutral 4. Declared shares
50/25/25 stratified give counts 10/6/4, actual shares
50.00/30.00/20.00, and signed differences 0.00/+5.00/-5.00
percentage points. Their absolute values sorted are 0/5/5, so the
median absolute difference is 5.00 points. An empty population has
an undefined median, never zero, and no tolerance band is applied.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay

LABELS = ["positive"] * 10 + ["negative"] * 6 + ["neutral"] * 4


def plain_file(count: int) -> bytes:
    return json.dumps(
        [
            {
                "id": f"M{no:02d}",
                "data": {"text": f"split median message {no}"},
                "annotations": [],
                "predictions": [],
            }
            for no in range(1, count + 1)
        ]
    ).encode()


class SplitMedianDifferenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_id = self._import("split-median-batch", plain_file(20))
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.batch_id, [sara["id"], omar["id"]], 20)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                index = int(assignment["external_id"][1:]) - 1
                self.store.submit(assignment["id"], [{"label": LABELS[index]}])

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, content: bytes) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "split-median.json",
            content,
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        return int(max(batch["id"] for batch in self.store.list_batches()))

    def test_median_absolute_difference(self) -> None:
        report = self.store.dataset_split(self.batch_id, "50", "25", "25", "7", "yes")
        self.assertEqual(report["median_absolute_difference"], "5.00")
        query = "train=50&validation=25&test=25&seed=7&stratified=yes"
        status, page = self.day.get(f"/batch/{self.batch_id}/split?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median absolute difference from declared: 5.00 points", page)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/split/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median absolute difference from declared: 5.00 points", sheet)
        status, content = self.day.get(f"/batch/{self.batch_id}/split.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(row["median_absolute_difference_points"], "5.00")

    def test_empty_population_undefined(self) -> None:
        empty_id = self._import("empty-median-batch", plain_file(1))
        report = self.store.dataset_split(empty_id, "50", "25", "25", "7", "no")
        self.assertIsNone(report["median_absolute_difference"])
        query = "train=50&validation=25&test=25&seed=7&stratified=no"
        status, page = self.day.get(f"/batch/{empty_id}/split?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median absolute difference from declared: undefined", page)
        status, sheet = self.day.get(f"/batch/{empty_id}/split/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median absolute difference from declared: undefined", sheet)


if __name__ == "__main__":
    unittest.main()
