"""Median annotations per submitted assignment on one task.

Hand-calculated first: detection task T1 imported with three
annotators' box sets already recorded: A5497 drew 3 boxes,
B5497 drew 1, C5497 drew 2. Counts 3/1/2, sorted 1/2/3, median
2.00 on the task screen, the printable sheet, and the last CSV
column of every one of the 3 rows. Task T2 has no submission at
all: undefined on screen and print, CSV header only ending in
the new column, never 0. Unit: counts 1/2 -> Fraction 3/2
(1.50); a None count (pending/withdrawn, no standing submission)
is excluded; no counts -> None.
"""

import csv
import io
import json
import unittest
from fractions import Fraction

from labelward.importers import parse_label_studio
from labelward.pages.batches_item_print import (
    median_annotations_per_submitted_assignment,
)
from tests.http_helper import HttpDay

LABELS = ["car", "dog"]
BOXES = {
    11: [("car", 0), ("dog", 20), ("car", 40)],
    12: [("car", 0)],
    13: [("car", 0), ("dog", 20)],
}
NAMES = {"11": "A5497", "12": "B5497", "13": "C5497"}


def batch_file() -> str:
    records = [
        {
            "id": "T1",
            "data": {"image": "t1.jpg", "text": "first"},
            "annotations": [
                {
                    "id": who,
                    "result": [
                        {
                            "id": f"r{who}-{no}",
                            "from_name": "label",
                            "to_name": "image",
                            "type": "rectanglelabels",
                            "value": {
                                "x": x,
                                "y": 0,
                                "width": 10,
                                "height": 10,
                                "rectanglelabels": [label],
                            },
                        }
                        for no, (label, x) in enumerate(boxes)
                    ],
                    "was_cancelled": False,
                    "completed_by": who,
                }
                for who, boxes in BOXES.items()
            ],
            "predictions": [],
        },
        {
            "id": "T2",
            "data": {"image": "t2.jpg", "text": "second"},
            "annotations": [],
            "predictions": [],
        },
    ]
    return json.dumps(records)


class ItemMedian5497Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_label_studio(
            batch_file(), LABELS, "detection", annotator_map=NAMES
        )
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "item-median-5497",
            "detection",
            LABELS,
            "label_studio",
            result,
            box_coord="percent",
        )
        assert batch_id is not None
        self.batch_id = batch_id
        self.items = {i["external_id"]: i for i in self.store.list_items(batch_id)}

    def tearDown(self) -> None:
        self.day.close()

    def test_unit_exact_fraction(self) -> None:
        median = median_annotations_per_submitted_assignment
        self.assertEqual(median([3, 1, 2]), Fraction(2))
        self.assertEqual(median([1, 2]), Fraction(3, 2))
        self.assertEqual(median([3, None, 1, 2]), Fraction(2))
        self.assertIsNone(median([]))
        self.assertIsNone(median([None]))

    def test_screen_print_csv_median_200(self) -> None:
        day = self.day
        item_id = self.items["T1"]["id"]
        status, page = day.get(f"/item/{item_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median annotations per submitted assignment: 2.00", page)
        status, sheet = day.get(f"/item/{item_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Median annotations per submitted assignment 2.00", sheet)
        status, raw, _ = day.request("GET", f"/item/{item_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(rows[0][-1], "median_annotations_per_submitted_assignment")
        self.assertEqual(len(rows), 4)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 3)

    def test_no_submission_undefined_never_zero(self) -> None:
        day = self.day
        item_id = self.items["T2"]["id"]
        status, page = day.get(f"/item/{item_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median annotations per submitted assignment: undefined", page)
        status, sheet = day.get(f"/item/{item_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Median annotations per submitted assignment undefined", sheet)
        status, raw, _ = day.request("GET", f"/item/{item_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(rows[0][-1], "median_annotations_per_submitted_assignment")
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
