"""Printable IoU disagreement review, hand-calculated first.

Threshold 0.5, Lina vs Yara on four detection tasks:
T1 both car[0,0,10,10]: matched 1, clean, absent from print.
T2 Lina car + =sign[20,20,10,10], Yara car only:
   matched 1, missing 1 (=sign), share 1/2 = 50.0%.
T3 Lina car[0,0,10,10], Yara car[5,0,10,10]: IoU 50/150 = 1/3,
   below 0.5, so matched 0, missing 1, extra 1, share 100.0%.
T4 both =sign + cat, Yara also dog[40,40,10,10]:
   matched 2, extra 1 (dog), share 1/3 = 33.3%.
Compared 4, needing review 3 (75.0%), clean 1, matched 4,
missing 2, extra 2, problems 0, worst first T3,T2,T4.
The printed page carries the same numbers as screen and CSV, no
form, and print CSS hides the back/CSV links. Without a threshold
print refuses (400, no default); a classification batch refuses
naming detection; an empty batch prints share undefined, never 0.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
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


class IouReviewPrintTest(unittest.TestCase):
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

    def test_print_matches_hand_calc_screen_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/iou-review/print?iou=0.5")
        self.assertEqual(status, 200)
        for needle in (
            "Threshold you chose: 0.5",
            "Tasks compared: 4",
            "Needing review: 3 (75.0%)",
            "Clean: 1",
            "Matched boxes: 4",
            "Missing boxes: 2",
            "Extra boxes: 2",
            "Problems: 0",
            "100.0%",
            "50.0%",
            "33.3%",
            "=sign",
            "dog",
            "@media print",
            "no-print",
        ):
            self.assertIn(needle, page)
        self.assertLess(page.index(">T3<"), page.index(">T2<"))
        self.assertLess(page.index(">T2<"), page.index(">T4<"))
        self.assertNotIn(">T1<", page)
        self.assertNotIn("<form", page)
        self.assertNotIn("<button", page)
        # Screen links to the printable page at the chosen threshold.
        status, screen = self.day.get(f"/batch/{self.batch_id}/iou-review?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/iou-review/print?iou=0.5", screen)
        # CSV carries the same queue in the same order.
        status, text = self.day.get(f"/batch/{self.batch_id}/iou-review.csv?iou=0.5")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual([r["task"] for r in rows], ["T3", "T2", "T4"])

    def test_print_refusals_and_empty_undefined(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/iou-review/print")
        self.assertEqual(status, 400)
        self.assertIn("threshold", page.lower())
        status, _ = self.day.get("/batch/999999/iou-review/print?iou=0.5")
        self.assertEqual(status, 404)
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
        status, page = self.day.get(f"/batch/{empty_id}/iou-review/print?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn("Tasks compared: 0", page)
        self.assertIn("undefined", page)
        self.assertIn("No disagreements at this threshold.", page)
        result = parse_csv("id,text\nC1,a\n", ["positive", "negative"])
        class_id, _ = self.store.create_batch_from_import(
            "words", "classification", ["positive", "negative"], "csv", result
        )
        assert class_id is not None
        status, page = self.day.get(f"/batch/{class_id}/iou-review/print?iou=0.5")
        self.assertEqual(status, 400)
        self.assertIn("detection", page)


if __name__ == "__main__":
    unittest.main()
