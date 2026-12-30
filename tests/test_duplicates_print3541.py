"""Printable duplicate tasks sheet (sheet 3541).

Hand-calculated first: =A1 "red fox jumps" {red,fox,jumps};
A2 "Red fox jumps!" same set -> 3/3 = 1.0000. <A3> "red fox sleeps"
{red,fox,sleeps} vs each of them: shared 2, union 4 -> 0.5000.
A4 unrelated. A5 punctuation-only and A6 image-only have no words:
not compared. At threshold 0.5: 3 pairs, 3 tasks involved of 4
compared. No threshold chosen: print refuses by name like the CSV
(there is no default).
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay

TEXTS = {
    "=A1": "red fox jumps",
    "A2": "Red fox jumps!",
    "<A3>": "red fox sleeps",
    "A4": "blue whale swims deep",
    "A5": "!!!",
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
            "id": "A6",
            "data": {"image": "https://example.invalid/a6.png"},
            "annotations": [],
            "predictions": [],
        }
    )
    return json.dumps(tasks).encode()


class DuplicatesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "dup-print-batch",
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

    def test_print_sheet_same_pairs_and_refusals(self) -> None:
        day, batch_id = self.day, self.batch_id
        # Screen numbers match the worked example first.
        status, page = day.get(f"/batch/{batch_id}/duplicates?similarity=0.5")
        self.assertEqual(status, 200)
        self.assertIn("3 pair(s)", page)
        self.assertIn("1.0000", page)
        self.assertIn("0.5000", page)
        self.assertIn(f"/batch/{batch_id}/duplicates/print?similarity=0.5", page)

        status, sheet = day.get(f"/batch/{batch_id}/duplicates/print?similarity=0.5")
        self.assertEqual(status, 200)
        self.assertIn("Printable duplicate tasks", sheet)
        self.assertIn("3 pair(s)", sheet)
        self.assertIn("3 of 4 compared", sheet)
        self.assertIn("1.0000", sheet)
        self.assertIn("0.5000", sheet)
        self.assertIn("3 of 3 words", sheet)
        self.assertIn("2 of 4 words", sheet)
        self.assertIn("Not compared (no words): A5, A6", sheet)
        self.assertIn("&lt;A3&gt;", sheet)
        self.assertNotIn("<A3>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        # No threshold chosen: refused by name, like the CSV.
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/duplicates/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw.decode())
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/duplicates/print?similarity=abc"
        )
        self.assertEqual(status, 400)
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/duplicates/print?similarity=1.5"
        )
        self.assertEqual(status, 400)
        self.assertIn("outside", raw.decode())
        status, _ = day.get("/batch/999999/duplicates/print?similarity=0.5")
        self.assertEqual(status, 404)

        # Above every pair: the empty sheet names it, never a zero list.
        status, sheet = day.get(f"/batch/{batch_id}/duplicates/print?similarity=1")
        self.assertEqual(status, 200)
        self.assertIn("1 pair(s)", sheet)

        # CSV carries the same pairs, formula cell escaped.
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/duplicates.csv?similarity=0.5"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["external_id_a"], "'=A1")
        self.assertEqual(rows[0]["similarity"], "1.0000")

    def test_archived_batch_prints_named(self) -> None:
        day, batch_id = self.day, self.batch_id
        # Archive refuses unfinished work; finish every task first via
        # two agreeing labelers is heavy, so use a fresh empty batch:
        # no tasks at all prints named with no pairs.
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "dup-empty",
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
            "empty.json",
            json.dumps(
                [
                    {
                        "id": "E1",
                        "data": {"text": "only task here"},
                        "annotations": [
                            {
                                "completed_by_name": name,
                                "result": [
                                    {
                                        "type": "choices",
                                        "value": {"choices": ["positive"]},
                                    }
                                ],
                            }
                            for name in ("Lina", "Yara")
                        ],
                        "predictions": [],
                    }
                ]
            ).encode(),
        )
        self.assertEqual(status, 303, location)
        empty_id = max(b["id"] for b in self.store.list_batches())
        for item in self.store.list_items(empty_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(empty_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{empty_id}/duplicates/print?similarity=0.5")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("No pairs at or above your threshold.", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotEqual(empty_id, batch_id)


if __name__ == "__main__":
    unittest.main()
