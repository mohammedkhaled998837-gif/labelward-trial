"""Printable box-agreement sheet, hand-calculated first (sheet 3552).

Threshold 0.3, Lina vs Yara:
T1 Lina car[0,0,10,10] + =sign[20,20,10,10]; Yara car[5,0,10,10]:
car IoU 50/150 = 0.3333 matched, =sign missing.
T2 both car[0,0,10,10] exact (IoU 1.0000), Yara extra dog[40,40,10,10].
Compared 2, matched 2, missing 1, extra 1, mean (1/3+1)/2 = 0.6667.
No threshold: print refuses by name like the CSV, no default invented.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["car", "dog", "=sign"]
BOXES = {
    "Lina": {
        "T1": [("car", [0, 0, 10, 10]), ("=sign", [20, 20, 10, 10])],
        "T2": [("car", [0, 0, 10, 10])],
    },
    "Yara": {
        "T1": [("car", [5, 0, 10, 10])],
        "T2": [("car", [0, 0, 10, 10]), ("dog", [40, 40, 10, 10])],
    },
}


class BoxesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in BOXES:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nT1,a\nT2,b\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "<boxes-3552>", "detection", LABELS, "csv", result, box_coord="pixels"
        )
        assert batch_id is not None
        self.batch_id = batch_id
        labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.store.assign_batch(batch_id, [labelers[name] for name in BOXES], 2)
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

    def test_print_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/boxes?iou=0.3")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/boxes/print?iou=0.3", page)

        status, sheet = day.get(f"/batch/{batch_id}/boxes/print?iou=0.3")
        self.assertEqual(status, 200)
        for text in (
            "Printable box agreement",
            "&lt;boxes-3552&gt;",
            "Threshold you chose: 0.3",
            "Tasks compared: 2",
            "Matched boxes: 2",
            "Missing boxes: 1",
            "Extra boxes: 1",
            "0.6667",
            "0.3333",
            "1.0000",
            "=sign",
            "dog",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<boxes-3552>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/boxes.csv?iou=0.3")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            [(r["task"], r["outcome"], r["label"], r["iou"]) for r in rows],
            [
                ("T1", "matched", "car", "0.3333"),
                ("T1", "missing", "=sign", ""),
                ("T2", "matched", "car", "1.0000"),
                ("T2", "extra", "dog", ""),
            ],
        )

    def test_refusals_empty_archived_unknown(self) -> None:
        day, batch_id = self.day, self.batch_id
        for suffix in ("", "?iou=", "?iou=0", "?iou=1.5", "?iou=high"):
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/boxes/print{suffix}"
            )
            self.assertEqual(status, 400, suffix)
            self.assertIn("threshold", raw.decode().lower())

        result = parse_csv("id,text\nE1,a\n", LABELS)
        empty_id, _ = self.store.create_batch_from_import(
            "empty boxes", "detection", LABELS, "csv", result, box_coord="pixels"
        )
        assert empty_id is not None
        status, sheet = day.get(f"/batch/{empty_id}/boxes/print?iou=0.3")
        self.assertEqual(status, 200)
        self.assertIn("Tasks compared: 0", sheet)
        self.assertIn("not measurable", sheet)
        self.assertNotIn("<form", sheet)

        result = parse_csv("id,text\nC1,a\n", ["positive", "negative"])
        class_id, _ = self.store.create_batch_from_import(
            "words", "classification", ["positive", "negative"], "csv", result
        )
        assert class_id is not None
        status, raw, _ = day.request("GET", f"/batch/{class_id}/boxes/print?iou=0.3")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{batch_id}/boxes/print?iou=0.3")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = day.get("/batch/999999/boxes/print?iou=0.3")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
