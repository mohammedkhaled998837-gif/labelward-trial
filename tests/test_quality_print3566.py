"""Printable per-labeler quality profile sheet (sheet 3566).

Hand-calculated first: 3 tasks double-labeled by =Sara and <Omar>.
Q1 both positive and Q3 both positive (final positive); Q2 =Sara
negative, <Omar> positive, adjudicated negative. Each submitted 3
and is compared with 3 finals: =Sara matched 3/3 = 1.0000 with no
errors; <Omar> matched 2/3 = 0.6667, chose positive x1 when final
was negative (Q2). Original equals current (no rework).
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

ANSWERS = {
    "Q1": {"=Sara": "positive", "<Omar>": "positive"},
    "Q2": {"=Sara": "negative", "<Omar>": "positive"},
    "Q3": {"=Sara": "positive", "<Omar>": "positive"},
}


def quality_file() -> bytes:
    tasks = [
        {
            "id": ext,
            "data": {"text": f"quality message {ext}"},
            "annotations": [
                {
                    "completed_by_name": name,
                    "result": [
                        {
                            "type": "choices",
                            "value": {"choices": [label]},
                        }
                    ],
                }
                for name, label in answers.items()
            ],
            "predictions": [],
        }
        for ext, answers in ANSWERS.items()
    ]
    return json.dumps(tasks).encode()


class QualityPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_label_studio(quality_file().decode(), ["positive", "negative"])
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "quality-print-batch",
            "classification",
            ["positive", "negative"],
            "label_studio",
            result,
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        status, _, location = self.day.post_form(
            f"/item/{items['Q2']['id']}/adjudicate",
            {
                "final_label": "negative",
                "reason": "Checked by hand.",
                "adjudicator": "QA lead",
            },
        )
        self.assertEqual(status, 303, location)

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_profiles_and_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        # Screen numbers match the worked example first.
        status, page = day.get(f"/batch/{batch_id}/quality")
        self.assertEqual(status, 200)
        self.assertIn("3/3 = 1.0000", page)
        self.assertIn("2/3 = 0.6667", page)
        self.assertIn(f"/batch/{batch_id}/quality/print", page)
        self.assertIn(f"/batch/{batch_id}/quality.csv", page)

        status, sheet = day.get(f"/batch/{batch_id}/quality/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable per-labeler quality", sheet)
        self.assertIn("Original answers (before rework)", sheet)
        self.assertIn("Current answers (after rework)", sheet)
        self.assertIn("3/3 = 1.0000", sheet)
        self.assertIn("2/3 = 0.6667", sheet)
        self.assertIn("chose positive x1 when final was negative", sheet)
        self.assertIn("Q2", sheet)
        self.assertIn("&lt;Omar&gt;", sheet)
        self.assertNotIn("<Omar>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, _ = day.get("/batch/999999/quality/print")
        self.assertEqual(status, 404)
        status, _ = day.get("/batch/999999/quality.csv")
        self.assertEqual(status, 404)

        # CSV carries the same profiles, formula cell escaped.
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/quality.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 4)  # original + current, 2 labelers
        sara = [r for r in rows if r["labeler"] == "'=Sara"]
        self.assertEqual(len(sara), 2)
        self.assertEqual({r["section"] for r in sara}, {"original", "current"})
        self.assertEqual(sara[0]["submitted"], "3")
        self.assertEqual(sara[0]["matched_final"], "3")
        self.assertEqual(sara[0]["compared_with_final"], "3")
        self.assertEqual(sara[0]["match_rate"], "1.0000")
        omar = [r for r in rows if r["labeler"] == "<Omar>"]
        self.assertEqual(omar[0]["match_rate"], "0.6667")
        self.assertIn("chose positive x1", omar[0]["confusion"])

    def test_archived_empty_batch_prints_named(self) -> None:
        day = self.day
        result = parse_label_studio(
            json.dumps(
                [
                    {
                        "id": "E1",
                        "data": {"text": "only task here"},
                        "annotations": [],
                        "predictions": [],
                    }
                ]
            ),
            ["positive", "negative"],
        )
        self.assertFalse(result["errors"], result["errors"])
        empty_batch_id, _ = self.store.create_batch_from_import(
            "quality-empty",
            "classification",
            ["positive", "negative"],
            "label_studio",
            result,
        )
        assert isinstance(empty_batch_id, int)
        empty_id = max(b["id"] for b in self.store.list_batches())
        for item in self.store.list_items(empty_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(empty_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{empty_id}/quality/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("No labeler profiles yet.", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotEqual(empty_id, self.batch_id)


if __name__ == "__main__":
    unittest.main()
