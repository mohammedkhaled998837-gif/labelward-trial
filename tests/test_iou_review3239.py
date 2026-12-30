"""IoU disagreement review queue, hand-calculated first.

Threshold 0.5, Lina vs Yara on four detection tasks:
T1 both car[0,0,10,10]: matched 1, clean.
T2 Lina car + =sign[20,20,10,10], Yara car only:
   matched 1, missing 1 (=sign), share 1/2 = 50%.
T3 Lina car[0,0,10,10], Yara car[5,0,10,10]: IoU 50/150 = 1/3,
   below 0.5, so matched 0, missing 1, extra 1, share 2/2 = 100%.
T4 both =sign + cat, Yara also dog[40,40,10,10]:
   matched 2, extra 1 (dog), share 1/3 = 33.3%.
Compared 4, needing review 3, clean 1, review share 75%,
matched 4, missing 2, extra 2, problems 0, worst first T3,T2,T4.
Threshold 0.3: T3 matches (1/3 >= 0.3), review 2, share 50%.
Nothing compared: review share undefined, never 0.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["car", "cat", "dog", "=sign"]
BOXES = {
    "Lina": {
        "T1": [("car", [0, 0, 10, 10])],
        "T2": [("car", [0, 0, 10, 10]), ("=sign", [20, 20, 10, 10])],
        "T3": [("car", [0, 0, 10, 10])],
        "T4": [("=sign", [0, 0, 10, 10]), ("cat", [20, 20, 10, 10])],
    },
    "Yara": {
        "T1": [("car", [0, 0, 10, 10])],
        "T2": [("car", [0, 0, 10, 10])],
        "T3": [("car", [5, 0, 10, 10])],
        "T4": [
            ("=sign", [0, 0, 10, 10]),
            ("cat", [20, 20, 10, 10]),
            ("dog", [40, 40, 10, 10]),
        ],
    },
}


class IouReviewTest(unittest.TestCase):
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

    def test_review_queue_hand_calc(self) -> None:
        report = self.store.iou_review(self.batch_id, 0.5)
        self.assertEqual(
            [row["external_id"] for row in report["rows"]],
            ["T3", "T2", "T4"],
        )
        self.assertEqual(
            (
                report["tasks_compared"],
                report["needing_review"],
                report["clean"],
                report["matched"],
                report["missing"],
                report["extra"],
                report["problems"],
            ),
            (4, 3, 1, 4, 2, 2, 0),
        )
        self.assertAlmostEqual(report["review_share"] or 0, 0.75)
        rows = {row["external_id"]: row for row in report["rows"]}
        self.assertAlmostEqual(rows["T3"]["share"] or 0, 1.0)
        self.assertEqual(
            (rows["T3"]["matched"], rows["T3"]["missing"], rows["T3"]["extra"]),
            (0, 1, 1),
        )
        self.assertIsNone(rows["T3"]["mean_iou"])
        self.assertAlmostEqual(rows["T2"]["share"] or 0, 0.5)
        self.assertEqual(rows["T2"]["missing_labels"], ["=sign"])
        self.assertAlmostEqual(rows["T4"]["share"] or 0, 1 / 3)
        self.assertEqual(rows["T4"]["extra_labels"], ["dog"])
        self.assertAlmostEqual(rows["T4"]["mean_iou"] or 0, 1.0)
        low = self.store.iou_review(self.batch_id, 0.3)
        self.assertEqual([row["external_id"] for row in low["rows"]], ["T2", "T4"])
        self.assertEqual((low["needing_review"], low["clean"]), (2, 2))
        self.assertAlmostEqual(low["review_share"] or 0, 0.5)

    def test_screen_csv_and_refusals(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/iou-review")
        self.assertEqual(status, 200)
        self.assertIn("threshold", page.lower())
        self.assertNotIn("75.0%", page)
        status, page = self.day.get(f"/batch/{self.batch_id}/iou-review?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn("75.0%", page)
        self.assertLess(page.index("T3"), page.index("T2"))
        self.assertLess(page.index("T2"), page.index("T4"))
        self.assertNotIn(">T1<", page)
        status, _ = self.day.get(f"/batch/{self.batch_id}/iou-review.csv")
        self.assertEqual(status, 400)
        status, text = self.day.get(f"/batch/{self.batch_id}/iou-review.csv?iou=0.5")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual([r["task"] for r in rows], ["T3", "T2", "T4"])
        self.assertEqual(rows[1]["missing_labels"], "'=sign")
        self.assertEqual(rows[0]["share_percent"], "100.0")
        self.assertEqual(rows[0]["threshold"], "0.5")
        with self.assertRaisesRegex(StoreError, "threshold"):
            self.store.iou_review(self.batch_id, 0)
        with self.assertRaisesRegex(StoreError, "threshold"):
            self.store.iou_review(self.batch_id, 1.5)

    def test_empty_and_classification_refused(self) -> None:
        result = parse_csv("id,text\nE1,a\n", LABELS)
        empty_id, _ = self.store.create_batch_from_import(
            "empty boxes",
            "detection",
            LABELS,
            "csv",
            result,
            box_coord="pixels",
        )
        assert empty_id is not None
        report = self.store.iou_review(empty_id, 0.5)
        self.assertEqual(report["tasks_compared"], 0)
        self.assertIsNone(report["review_share"])
        self.assertEqual(report["rows"], [])
        result = parse_csv("id,text\nC1,a\n", ["positive", "negative"])
        class_id, _ = self.store.create_batch_from_import(
            "words", "classification", ["positive", "negative"], "csv", result
        )
        assert class_id is not None
        with self.assertRaisesRegex(StoreError, "detection"):
            self.store.iou_review(class_id, 0.5)


if __name__ == "__main__":
    unittest.main()
