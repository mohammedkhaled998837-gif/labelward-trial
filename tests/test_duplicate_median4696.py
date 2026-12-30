"""Median similarity of listed duplicate pairs (sheet 4696).

Hand-calculated first: A1/A2 "red fox jumps" score 1; A4
"red fox jumps high" against each scores 3/4 = 0.75; A3
"red fox sleeps" against each of A1/A2 scores 2/4 = 0.5. At the
lead-chosen threshold 0.5, five similarities sorted are
0.5, 0.5, 0.75, 0.75, 1, so the median is 0.7500. Two disjoint
pairs scoring 1/3 and 1/2 have median (1/3 + 1/2) / 2 = 5/12.
No listed pair leaves the median undefined, never 0.
"""

import csv
import io
import json
import unittest

from labelward.duplicates import duplicate_report
from labelward.store_batches_types import ItemRow
from tests.http_helper import HttpDay

TEXTS = {
    "A1": "red fox jumps",
    "A2": "red fox jumps",
    "A3": "red fox sleeps",
    "A4": "red fox jumps high",
}


def item(item_id: int, external_id: str, text: str) -> ItemRow:
    return {
        "id": item_id,
        "batch_id": 1,
        "external_id": external_id,
        "text": text,
        "image": None,
        "width": None,
        "height": None,
        "position": item_id,
        "metadata": {},
        "source": None,
    }


class DuplicateMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "dup-median-batch",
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
            "dup-median.json",
            json.dumps(
                [
                    {
                        "id": external_id,
                        "data": {"text": text},
                        "annotations": [],
                        "predictions": [],
                    }
                    for external_id, text in TEXTS.items()
                ]
            ).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.day.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_median_on_screen_print_and_csv(self) -> None:
        report = self.day.store.duplicate_tasks(self.batch_id, 0.5)
        self.assertEqual(len(report["pairs"]), 5)
        self.assertEqual(report["median_similarity"], 0.75)

        status, page = self.day.get(f"/batch/{self.batch_id}/duplicates?similarity=0.5")
        self.assertEqual(status, 200)
        self.assertIn("median similarity 0.7500", page)

        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/duplicates/print?similarity=0.5"
        )
        self.assertEqual(status, 200)
        self.assertIn("median similarity 0.7500", sheet)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/duplicates.csv?similarity=0.5"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 5)
        self.assertEqual({row["median_similarity"] for row in rows}, {"0.7500"})

    def test_even_count_and_no_pairs(self) -> None:
        even = duplicate_report(
            [
                item(1, "B1", "alpha beta"),
                item(2, "B2", "alpha gamma"),
                item(3, "C1", "delta epsilon zeta"),
                item(4, "C2", "delta epsilon eta"),
            ],
            0.3,
        )
        self.assertEqual(len(even["pairs"]), 2)
        self.assertAlmostEqual(even["median_similarity"] or 0, 5 / 12)

        empty = duplicate_report(
            [item(1, "D1", "alpha beta"), item(2, "D2", "gamma delta")],
            0.5,
        )
        self.assertEqual(empty["pairs"], [])
        self.assertIsNone(empty["median_similarity"])


if __name__ == "__main__":
    unittest.main()
