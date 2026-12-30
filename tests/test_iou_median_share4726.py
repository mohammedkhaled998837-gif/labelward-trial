"""Median disagreement share of the IoU review queue, by hand first.

Same fixture as test_iou_review3239, threshold 0.5: review rows
T3 share 100%, T2 share 50%, T4 share 33.3%, so the median
disagreement share is 50.0% beside the 75% review share.
Threshold 0.3 leaves T2 (50%) and T4 (33.3%): median
(50 + 33.333...) / 2 = 41.666...%, shown 41.7%.
Nothing compared, or only problem rows with no share: the median
is undefined, never 0.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay
from tests.test_iou_review3239 import BOXES, LABELS


class IouMedianShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in BOXES:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nT1,a\nT2,b\nT3,c\nT4,d\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "street review",
            "detection",
            LABELS,
            "csv",
            result,
            box_coord="pixels",
        )
        assert batch_id is not None
        self.batch_id = batch_id
        labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.store.assign_batch(batch_id, [labelers[name] for name in BOXES], 4)
        for name, by_task in BOXES.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(labelers[name])
            }
            for ext, boxes in by_task.items():
                self.store.submit(
                    queue[ext]["id"],
                    [
                        {"label": label, "bbox": bbox, "coord": "pixels"}
                        for label, bbox in boxes
                    ],
                )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_share_hand_calc(self) -> None:
        report = self.store.iou_review(self.batch_id, 0.5)
        self.assertAlmostEqual(report["median_share"] or 0, 0.5)
        low = self.store.iou_review(self.batch_id, 0.3)
        self.assertAlmostEqual(low["median_share"] or 0, (0.5 + 1 / 3) / 2)

    def test_screen_print_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/iou-review?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn("Median disagreement share: 50.0%", page)
        status, printed = self.day.get(
            f"/batch/{self.batch_id}/iou-review/print?iou=0.5"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median disagreement share: 50.0%", printed)
        status, text = self.day.get(f"/batch/{self.batch_id}/iou-review.csv?iou=0.5")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["median_share_percent"] for row in rows}, {"50.0"})

    def test_empty_undefined(self) -> None:
        from labelward.iou_review import iou_review_summary

        report = iou_review_summary(
            {
                "threshold": 0.5,
                "tasks_compared": 0,
                "matched": 0,
                "missing": 0,
                "extra": 0,
                "mean_iou": None,
                "median_iou": None,
                "mean_dice": None,
                "rows": [],
            }
        )
        self.assertIsNone(report["median_share"])
        self.assertIsNone(report["review_share"])


if __name__ == "__main__":
    unittest.main()
