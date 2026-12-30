"""Printable gold difficulty sheet, hand-calculated first.

Two labelers Sara and Omar, labels positive/negative/neutral.
=H expected neutral: positive, positive -> 0/2 = 0.0%, hardest,
wrong positive x2. M expected negative: negative, positive ->
1/2 = 50.0%, wrong positive x1. E expected positive: positive,
positive -> 2/2 = 100.0%. U expected positive, answered by none:
rate undefined (never 0), lists last. W expected negative,
answered positive twice then withdrawn: out of the ranking,
counted withdrawn. Overall over active gold: 3 correct of 6
answered = 50.0%. Print order hardest first: =H, M, E, U.
"""

import json
import unittest

from tests.http_helper import HttpDay

GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"=H,hard <gold>,neutral\n"
    b"M,mid gold,negative\n"
    b"E,easy gold,positive\n"
    b"U,unanswered gold,positive\n"
    b"W,withdrawn gold,negative\n"
)
ANSWERS = {
    "Sara": {"=H": "positive", "M": "negative", "E": "positive", "W": "positive"},
    "Omar": {"=H": "positive", "M": "positive", "E": "positive", "W": "positive"},
}


class GoldDifficultyPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ANSWERS:
            status, _, loc = self.day.post_form(
                "/labelers", {"name": name}, "/labelers"
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", loc or "")
        task = {
            "id": "R1",
            "data": {"text": "real one", "received_date": "2026-12-20"},
            "annotations": [],
            "predictions": [],
        }
        status, _, loc = self.day.post_multipart(
            "/import",
            {
                "batch_name": "difficulty <print>",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "received_date",
                "annotator_map": "11=Sara\n12=Omar",
                "date_order": "unambiguous",
            },
            "batch_file",
            "real.json",
            json.dumps([task]).encode(),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", loc or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.assertEqual(
            self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")["added"], 5
        )
        self.assertEqual(
            self.store.assign_gold(
                self.batch_id, [labelers[name] for name in ANSWERS], "QA lead"
            ),
            10,
        )
        for name, by_ext in ANSWERS.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(labelers[name])
            }
            for ext, label in by_ext.items():
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        w_item = next(
            g["item_id"]
            for g in self.store.list_gold(self.batch_id)
            if g["external_id"] == "W"
        )
        self.store.set_gold_status(
            self.batch_id, w_item, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc(self) -> None:
        status, screen = self.day.get(f"/batch/{self.batch_id}/gold-difficulty")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/gold-difficulty/print", screen)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/gold-difficulty/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold difficulty", sheet)
        self.assertIn("difficulty &lt;print&gt;", sheet)
        self.assertIn("hard &lt;gold&gt;", sheet)
        self.assertIn("3 correct of 6 answered", sheet)
        self.assertIn("50.0%", sheet)
        self.assertIn("0.0%", sheet)
        self.assertIn("100.0%", sheet)
        self.assertIn("undefined (nothing answered yet)", sheet)
        self.assertIn("positive ×2", sheet)
        order = [sheet.index(f"<td>{ext}</td>") for ext in ("=H", "M", "E", "U")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn("<td>W</td>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/gold-difficulty.csv"
        )
        self.assertEqual(status, 200)
        self.assertIn("'=H", raw.decode("utf-8"))

    def test_unknown_and_empty_named(self) -> None:
        status, _ = self.day.get("/batch/999999/gold-difficulty/print")
        self.assertEqual(status, 404)
