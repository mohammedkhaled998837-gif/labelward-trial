"""Median matched-box IoU beside the mean, hand-calculated first.

Three matched pairs at threshold 0.3:
- [0,0,10,10] vs [5,0,10,10]: intersection 50, union 150, IoU 1/3.
- [0,0,10,10] vs [0,0,5,10]: intersection 50, union 100, IoU 1/2.
- identical [0,0,10,10] boxes: IoU 1.
Sorted IoUs are 1/3, 1/2, 1, so the median is 0.5000 beside the
mean (1/3 + 1/2 + 1) / 3 = 11/18 = 0.6111. The first two alone have
median (1/3 + 1) / 2 = 2/3 = 0.6667. No matched pair means the
median is undefined, never an invented 0.
"""

import csv
import io
import unittest

from labelward.box_agreement import match_boxes
from labelward.importers import parse_csv
from labelward.store_common import Annotation
from tests.http_helper import HttpDay


def box(x: float, width: float) -> Annotation:
    return {"label": "car", "bbox": [x, 0.0, width, 10.0], "coord": "pixels"}


class BoxMedianIouTest(unittest.TestCase):
    def test_median_odd_even_and_undefined(self) -> None:
        odd = match_boxes(
            [box(0, 10), box(20, 10), box(40, 10)],
            [box(5, 10), box(20, 5), box(40, 10)],
            0.3,
        )
        self.assertEqual(len(odd["matched"]), 3)
        self.assertAlmostEqual(odd["median_iou"] or 0, 0.5)
        self.assertAlmostEqual(odd["mean_iou"] or 0, 11 / 18)

        even = match_boxes([box(0, 10), box(20, 10)], [box(5, 10), box(20, 10)], 0.3)
        self.assertAlmostEqual(even["median_iou"] or 0, 2 / 3)

        empty = match_boxes(
            [box(0, 10)],
            [{"label": "dog", "bbox": [0.0, 0.0, 10.0, 10.0], "coord": "pixels"}],
            0.3,
        )
        self.assertEqual(empty["matched"], [])
        self.assertIsNone(empty["median_iou"])
        self.assertIsNone(empty["mean_iou"])

    def test_screen_print_and_csv_carry_the_same_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            labels = ["car", "dog"]
            for name in ("Lina", "Yara"):
                store.add_labeler(name)
            result = parse_csv("id,text\nT1,a\nT2,b\nT3,c\n", labels)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "median boxes", "detection", labels, "csv", result, box_coord="pixels"
            )
            assert batch_id is not None
            labelers = {entry["name"]: entry["id"] for entry in store.list_labelers()}
            store.assign_batch(batch_id, [labelers["Lina"], labelers["Yara"]], 3)
            answers = {
                "Lina": {"T1": box(0, 10), "T2": box(0, 10), "T3": box(0, 10)},
                "Yara": {"T1": box(5, 10), "T2": box(0, 5), "T3": box(0, 10)},
            }
            for name, by_task in answers.items():
                queue = {
                    assignment["external_id"]: assignment
                    for assignment in store.assignments_for_labeler(labelers[name])
                }
                for external_id, annotation in by_task.items():
                    store.submit(queue[external_id]["id"], [annotation])

            report = store.box_agreement(batch_id, 0.3)
            self.assertEqual(report["matched"], 3)
            self.assertAlmostEqual(report["median_iou"] or 0, 0.5)
            self.assertAlmostEqual(report["mean_iou"] or 0, 11 / 18)

            for suffix in ("boxes?iou=0.3", "boxes/print?iou=0.3"):
                status, page = day.get(f"/batch/{batch_id}/{suffix}")
                self.assertEqual(status, 200, suffix)
                self.assertIn("Mean IoU of matched boxes: 0.6111", page)
                self.assertIn("Median IoU of matched boxes: 0.5000", page)
                self.assertIn("NIST/SEMATECH", page)

            status, raw, _ = day.request("GET", f"/batch/{batch_id}/boxes.csv?iou=0.3")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual(len(rows), 3)
            self.assertEqual([row["median_iou"] for row in rows], ["0.5000"] * 3)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
