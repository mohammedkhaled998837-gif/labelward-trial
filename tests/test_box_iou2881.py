"""Box agreement IoU, hand-calculated first (sheet 2881).

A: car[0,0,10,10], car[20,20,10,10], dog[40,40,10,10]
B: car[5,0,10,10], car[20,20,10,10], cat[40,40,10,10]
IoU car pair1 = 50/150 = 1/3; car pair2 = 1; dog/cat differ by label.
Threshold 0.3: matched 2, mean 2/3, missing 1, extra 1.
Threshold 0.5: matched 1, mean 1, missing 2, extra 2.
Week (COCO fixture, Omar person[100,80,60,200] everywhere, thr 0.5):
matched 1, missing 4, extra 2, mean IoU 1; delivery 3 images/5 boxes.
"""

import json
import pathlib
import unittest

from labelward import exporters
from labelward.box_agreement import box_iou, match_boxes
from labelward.importers import parse_coco
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

A = [
    {"label": "car", "bbox": [0.0, 0.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "car", "bbox": [20.0, 20.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "dog", "bbox": [40.0, 40.0, 10.0, 10.0], "coord": "pixels"},
]
B = [
    {"label": "car", "bbox": [5.0, 0.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "car", "bbox": [20.0, 20.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "cat", "bbox": [40.0, 40.0, 10.0, 10.0], "coord": "pixels"},
]


class BoxIouTest(unittest.TestCase):
    def test_iou_values_and_degenerate_named(self) -> None:
        self.assertAlmostEqual(box_iou(A[0]["bbox"], B[0]["bbox"]), 1 / 3)
        self.assertEqual(box_iou(A[1]["bbox"], B[1]["bbox"]), 1.0)
        self.assertEqual(box_iou([0.0, 0.0, 10.0, 10.0], [20.0, 0.0, 10.0, 10.0]), 0.0)
        with self.assertRaisesRegex(ValueError, "degenerate"):
            box_iou([0.0, 0.0, 0.0, 10.0], B[0]["bbox"])

    def test_matching_thresholds_missing_extra(self) -> None:
        low = match_boxes(A, B, 0.3)
        self.assertEqual(len(low["matched"]), 2)
        self.assertAlmostEqual(low["mean_iou"] or 0, 2 / 3)
        self.assertEqual([b["label"] for b in low["missing"]], ["dog"])
        self.assertEqual([b["label"] for b in low["extra"]], ["cat"])
        self.assertEqual(low["method"], "optimal")
        high = match_boxes(A, B, 0.5)
        self.assertEqual(len(high["matched"]), 1)
        self.assertEqual(high["mean_iou"], 1.0)
        self.assertEqual(len(high["missing"]), 2)
        self.assertEqual(len(high["extra"]), 2)

    def test_degenerate_and_coord_mismatch_named_not_matched(self) -> None:
        a = A + [{"label": "car", "bbox": [0.0, 0.0, 0.0, 10.0], "coord": "pixels"}]
        b = B + [{"label": "car", "bbox": [0.0, 0.0, 10.0, 10.0], "coord": "percent"}]
        result = match_boxes(a, b, 0.3)
        self.assertEqual(len(result["matched"]), 2)
        named = " ".join(result["problems"])
        self.assertIn("degenerate", named)
        self.assertIn("percent", named)


class BoxIouWeekTest(unittest.TestCase):
    def test_coco_week_screen_export_and_delivery(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
            result = parse_coco(content, existing_annotator="Sara")
            batch_id, _ = store.create_batch_from_import(
                "Street scenes",
                "detection",
                None,
                "coco",
                result,
                box_coord="pixels",
            )
            assert batch_id is not None
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
            for assignment in store.assignments_for_labeler(omar["id"]):
                store.submit(
                    assignment["id"],
                    [
                        {
                            "label": "person",
                            "bbox": [100, 80, 60, 200],
                            "coord": "pixels",
                        }
                    ],
                )
            report = store.box_agreement(batch_id, 0.5)
            self.assertEqual(report["matched"], 1)
            self.assertEqual(report["missing"], 4)
            self.assertEqual(report["extra"], 2)
            self.assertEqual(report["mean_iou"], 1.0)
            # No threshold: screen asks the leader, export refuses.
            status, page = day.get(f"/batch/{batch_id}/boxes")
            self.assertEqual(status, 200)
            self.assertIn("threshold", page.lower())
            self.assertNotIn("Matched boxes: 1", page)
            status, page = day.get(f"/batch/{batch_id}/boxes?iou=0.5")
            self.assertEqual(status, 200)
            self.assertIn("Matched boxes: 1", page)
            self.assertIn("Missing boxes: 4", page)
            self.assertIn("Extra boxes: 2", page)
            status, csv_text = day.get(f"/batch/{batch_id}/boxes.csv?iou=0.5")
            self.assertEqual(status, 200)
            self.assertIn("matched", csv_text)
            self.assertIn("missing", csv_text)
            status, _ = day.get(f"/batch/{batch_id}/boxes.csv")
            self.assertEqual(status, 400)
            # Week continues: adjudicate Sara finals and deliver.
            quality = store.quality(batch_id)
            for state in quality["states"]:
                sara_sub = next(
                    s for s in state["all_submissions"] if s["labeler_name"] == "Sara"
                )
                store.adjudicate(
                    state["item"]["id"],
                    sara_sub["annotations"],
                    "Sara's boxes match the scene.",
                    "QA lead",
                )
            delivery = exporters.make_delivery(
                store, batch_id, "coco", created_by="QA lead"
            )
            payload = json.loads(delivery["content"].decode("utf-8"))
            self.assertEqual(len(payload["images"]), 3)
            self.assertEqual(len(payload["annotations"]), 5)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
