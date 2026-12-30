"""Actual split share beside the declared share, hand first (4717).

20 finals: positive 10, negative 6, neutral 4. Declared shares
50/25/25 stratified give counts 10/6/4 (sheet 2929), so the actual
shares are 10/20=50.00%, 6/20=30.00%, 4/20=20.00% and the
differences from declared are 0.00, +5.00, -5.00 percentage points.
An empty population has undefined actual shares, never zero.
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
                "id": f"S{no:02d}",
                "data": {"text": f"split message {no}"},
                "annotations": [],
                "predictions": [],
            }
            for no in range(1, count + 1)
        ]
    ).encode()


class SplitActualShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_id = self._import("split-batch", plain_file(20))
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
            "split.json",
            content,
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        return int(max(batch["id"] for batch in self.store.list_batches()))

    def test_actual_share_and_difference(self) -> None:
        report = self.store.dataset_split(self.batch_id, "50", "25", "25", "7", "yes")
        self.assertEqual(report["counts"], {"train": 10, "validation": 6, "test": 4})
        self.assertEqual(
            report["actual"],
            {"train": "50.00", "validation": "30.00", "test": "20.00"},
        )
        self.assertEqual(
            report["difference"],
            {"train": "0.00", "validation": "+5.00", "test": "-5.00"},
        )
        query = "train=50&validation=25&test=25&seed=7&stratified=yes"
        status, page = self.day.get(f"/batch/{self.batch_id}/split?{query}")
        self.assertEqual(status, 200)
        self.assertIn("validation 6 (30.00%, +5.00 points", page)
        self.assertIn("test 4 (20.00%, -5.00 points", page)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/split/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("validation 6 (30.00%, +5.00 points", sheet)
        status, content = self.day.get(f"/batch/{self.batch_id}/split.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(row["actual_train_percent"], "50.00")
            self.assertEqual(row["actual_validation_percent"], "30.00")
            self.assertEqual(row["actual_test_percent"], "20.00")
            self.assertEqual(row["train_difference_points"], "0.00")
            self.assertEqual(row["validation_difference_points"], "+5.00")
            self.assertEqual(row["test_difference_points"], "-5.00")

    def test_empty_population_undefined(self) -> None:
        empty_id = self._import("empty-batch", plain_file(1))
        report = self.store.dataset_split(empty_id, "50", "25", "25", "7", "no")
        self.assertEqual(report["population"], 0)
        self.assertEqual(
            report["actual"],
            {"train": None, "validation": None, "test": None},
        )
        self.assertEqual(
            report["difference"],
            {"train": None, "validation": None, "test": None},
        )


if __name__ == "__main__":
    unittest.main()
