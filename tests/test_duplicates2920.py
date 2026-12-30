"""Duplicate / near-duplicate tasks at a leader-chosen threshold.

Hand-calculated first (sheet 2920): similarity is Jaccard over
normalized word sets. D1 "the cat sat", D2 "The cat sat!" -> 3/3 = 1.
D3 "=the cat sat down" vs D1/D2 -> 3/4 = 0.75. D4 unrelated -> 0.
D5 punctuation only and D6 image-only have no words: not compared.
At 0.75: 3 pairs, 3 tasks. At 0.76 and at 1: 1 pair.
"""

import csv
import io
import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay

TEXTS = {
    "D1": "the cat sat",
    "D2": "The cat sat!",
    "D3": "=the cat sat down",
    "D4": "dogs bark loudly",
    "D5": "!!!",
}


def dup_file() -> bytes:
    tasks = [
        {
            "id": ext,
            "data": {"text": text},
            "annotations": [],
            "predictions": [],
        }
        for ext, text in TEXTS.items()
    ]
    tasks.append(
        {
            "id": "D6",
            "data": {"image": "https://example.invalid/d6.png"},
            "annotations": [],
            "predictions": [],
        }
    )
    return json.dumps(tasks).encode()


class DuplicatesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "dup-batch",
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
            "dup.json",
            dup_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_threshold_pairs_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/duplicates", batch_page)

        status, page = day.get(f"/batch/{batch_id}/duplicates")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        self.assertNotIn("D1", page)
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/duplicates.csv")
        self.assertEqual(status, 400)
        self.assertIn("choose", raw.decode().lower())

        report = store.duplicate_tasks(batch_id, 0.75)
        self.assertEqual(
            [
                (p["external_id_a"], p["external_id_b"], round(p["similarity"], 4))
                for p in report["pairs"]
            ],
            [("D1", "D2", 1.0), ("D1", "D3", 0.75), ("D2", "D3", 0.75)],
        )
        self.assertEqual(report["tasks_involved"], 3)
        self.assertEqual(report["tasks_compared"], 4)
        self.assertEqual(report["not_compared"], ["D5", "D6"])
        self.assertEqual(len(store.duplicate_tasks(batch_id, 0.76)["pairs"]), 1)
        self.assertEqual(len(store.duplicate_tasks(batch_id, 1)["pairs"]), 1)

        status, page = day.get(f"/batch/{batch_id}/duplicates?similarity=0.75")
        self.assertEqual(status, 200)
        self.assertIn("3 pair(s)", page)
        self.assertIn("1.0000", page)
        self.assertIn("0.7500", page)
        self.assertIn("D5", page)
        self.assertIn(f"/batch/{batch_id}/duplicates.csv?similarity=0.75", page)

        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/duplicates.csv?similarity=0.75"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            [(r["external_id_a"], r["external_id_b"]) for r in rows],
            [("D1", "D2"), ("D1", "D3"), ("D2", "D3")],
        )
        self.assertEqual({r["threshold"] for r in rows}, {"0.75"})
        self.assertIn("'=the cat sat down", raw.decode())

    def test_bad_threshold_refused_by_name(self) -> None:
        for bad in (0, -0.5, 1.5):
            with self.assertRaises(StoreError):
                self.store.duplicate_tasks(self.batch_id, bad)
        for text in ("0", "1.5", "banana", ""):
            status, page = self.day.get(
                f"/batch/{self.batch_id}/duplicates?similarity={text}"
            )
            self.assertEqual(status, 200, text)
            if text:
                self.assertIn("Refused", page, text)
            self.assertNotIn("pair(s) at or above", page, text)
            status, raw, _ = self.day.request(
                "GET", f"/batch/{self.batch_id}/duplicates.csv?similarity={text}"
            )
            self.assertEqual(status, 400, text)


if __name__ == "__main__":
    unittest.main()
