"""Printable prediction uncertainty queue sheet (sheet 3473).

Hand-calculated first: tasks =Q1 positive 0.31 (markup text),
Q2 negative 0.47, Q3 positive 0.47, Q4 negative 0.88, Q5 a
prediction with no score, Q6 none. At the lead's 0.50 threshold:
tasks 6, scored 4, below 3 (=Q1, Q2, Q3 least-confident first),
at-or-above 1, no-score 1, no-prediction 1. The print sheet reads
the same store.uncertainty_queue as the screen and CSV, so the
numbers cannot differ. No threshold entered: print refused by
name like the CSV, never an invented default.
"""

import json
import unittest
from collections.abc import Mapping

from tests.http_helper import HttpDay


def prediction(score: float | None, label: str) -> list[dict[str, object]]:
    entry: dict[str, object] = {
        "model_version": "m3473",
        "result": [{"type": "choices", "value": {"choices": [label]}}],
    }
    if score is not None:
        entry["score"] = score
    return [entry]


PREDICTIONS: dict[str, object] = {
    "=Q1": prediction(0.31, "positive"),
    "Q2": prediction(0.47, "negative"),
    "Q3": prediction(0.47, "positive"),
    "Q4": prediction(0.88, "negative"),
    "Q5": prediction(None, "positive"),
    "Q6": [],
}
TEXTS = {"=Q1": "<b>alpha</b>"}


def batch_file(predictions: Mapping[str, object]) -> bytes:
    tasks = [
        {
            "id": ext,
            "data": {"text": TEXTS.get(ext, f"message {ext}")},
            "annotations": [],
            "predictions": preds,
        }
        for ext, preds in predictions.items()
    ]
    return json.dumps(tasks).encode()


class UncertaintyPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "uncertainty-print-batch",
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
            "uncertainty-print.json",
            batch_file(PREDICTIONS),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_queue_as_screen_and_csv(self) -> None:
        status, screen = self.day.get(
            f"/batch/{self.batch_id}/uncertainty?threshold=0.50"
        )
        self.assertEqual(status, 200)
        self.assertIn(
            f"/batch/{self.batch_id}/uncertainty/print?threshold=0.5000",
            screen,
        )
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/uncertainty/print?threshold=0.50"
        )
        self.assertEqual(status, 200)
        self.assertIn("Printable prediction uncertainty queue", sheet)
        self.assertIn("3 of 6 task(s) below 0.5000", sheet)
        self.assertIn("scored 4", sheet)
        self.assertIn("at or above 1", sheet)
        self.assertIn("prediction with no score 1", sheet)
        self.assertIn("no prediction 1", sheet)
        for needle in ("0.3100", "=Q1", "positive", "Q2", "Q3", "m3473"):
            self.assertIn(needle, sheet)
        self.assertLess(sheet.index("=Q1"), sheet.index("Q2"))
        self.assertLess(sheet.index("Q2"), sheet.index("Q3"))
        self.assertNotIn("Q4", sheet.split("no prediction 1", 1)[1])
        self.assertIn("&lt;b&gt;alpha&lt;/b&gt;", sheet)
        self.assertNotIn("<b>alpha</b>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, csv_text = self.day.get(
            f"/batch/{self.batch_id}/uncertainty.csv?threshold=0.50"
        )
        self.assertEqual(status, 200)
        self.assertIn("'=Q1", csv_text)
        self.assertIn("0.3100,0.5000", csv_text)

    def test_print_refusals_and_archived(self) -> None:
        status, body = self.day.get(f"/batch/{self.batch_id}/uncertainty/print")
        self.assertEqual(status, 400)
        self.assertIn("choose a confidence threshold", body)
        status, body = self.day.get(
            f"/batch/{self.batch_id}/uncertainty/print?threshold=1.5"
        )
        self.assertEqual(status, 400)
        self.assertIn("outside (0, 1]", body)
        status, _ = self.day.get("/batch/999999/uncertainty/print?threshold=0.50")
        self.assertEqual(status, 404)
        for item in self.store.list_items(self.batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(self.batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/uncertainty/print?threshold=0.50"
        )
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("3 of 6 task(s) below 0.5000", sheet)


if __name__ == "__main__":
    unittest.main()
