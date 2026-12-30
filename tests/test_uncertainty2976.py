"""Prediction uncertainty queue at the lead's threshold.

Hand-calculated first (sheet 2976): tasks U1..U6 with predictions
U1 positive 0.42, U2 negative 0.55, U3 positive 0.90,
U4 negative 0.55, U5 a prediction with no score, U6 none.
Threshold 0.60: queue U1, U2, U4 (confidence ascending, ties by
task id); scored 4, below 3, at-or-above 1, no-score 1,
no-prediction 1, tasks 6. Threshold 0.55: below is U1 only
(strictly below). Blank, 0, 1.5, and text thresholds are refused
by name; CSV without a threshold refuses. A score outside [0, 1]
rejects that record by name. Predictions are not labeler work:
agreement counts stay empty.
"""

import csv
import io
import json
import unittest
from collections.abc import Mapping

from labelward.store_common import StoreError
from tests.http_helper import HttpDay

PREDICTIONS = {
    "U1": [
        {
            "model_version": "m1",
            "score": 0.42,
            "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
        }
    ],
    "U2": [
        {
            "model_version": "m1",
            "score": 0.55,
            "result": [{"type": "choices", "value": {"choices": ["negative"]}}],
        }
    ],
    "U3": [
        {
            "model_version": "m1",
            "score": 0.90,
            "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
        }
    ],
    "U4": [
        {
            "model_version": "m1",
            "score": 0.55,
            "result": [{"type": "choices", "value": {"choices": ["negative"]}}],
        }
    ],
    "U5": [
        {
            "model_version": "m1",
            "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
        }
    ],
    "U6": [],
}


def batch_file(predictions: Mapping[str, object]) -> bytes:
    tasks = [
        {
            "id": ext,
            "data": {"text": f"message {ext}"},
            "annotations": [],
            "predictions": preds,
        }
        for ext, preds in predictions.items()
    ]
    return json.dumps(tasks).encode()


class UncertaintyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "uncertainty-batch",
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
            "uncertainty.json",
            batch_file(PREDICTIONS),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_queue_at_lead_threshold(self) -> None:
        report = self.store.uncertainty_queue(self.batch_id, "0.60")
        self.assertEqual(report["tasks"], 6)
        self.assertEqual(report["scored"], 4)
        self.assertEqual(report["below"], 3)
        self.assertEqual(report["at_or_above"], 1)
        self.assertEqual(report["no_score"], 1)
        self.assertEqual(report["no_prediction"], 1)
        self.assertEqual(
            [(r["external_id"], r["predicted_label"]) for r in report["rows"]],
            [("U1", "positive"), ("U2", "negative"), ("U4", "negative")],
        )
        exact = self.store.uncertainty_queue(self.batch_id, "0.55")
        self.assertEqual([r["external_id"] for r in exact["rows"]], ["U1"])
        # Predictions are not labeler work.
        quality = self.store.quality(self.batch_id)
        self.assertEqual(quality["items_total"], 6)
        self.assertEqual(quality["final_total"], 0)

    def test_screen_csv_and_refusals(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/uncertainty")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        status, page = self.day.get(
            f"/batch/{self.batch_id}/uncertainty?threshold=0.60"
        )
        self.assertEqual(status, 200)
        self.assertIn("U1", page)
        self.assertIn("0.4200", page)
        status, _ = self.day.get(f"/batch/{self.batch_id}/uncertainty.csv")
        self.assertEqual(status, 400)
        status, body = self.day.get(
            f"/batch/{self.batch_id}/uncertainty.csv?threshold=0.60"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual([r["external_id"] for r in rows], ["U1", "U2", "U4"])
        self.assertEqual(rows[0]["threshold"], "0.6000")
        self.assertEqual(rows[0]["confidence"], "0.4200")
        for bad in ("", "0", "1.5", "high", "-0.2"):
            with self.assertRaises(StoreError, msg=bad):
                self.store.uncertainty_queue(self.batch_id, bad)

    def test_bad_score_rejects_record_by_name(self) -> None:
        bad = dict(PREDICTIONS)
        bad["U1"] = [{"score": 1.4, "result": []}]
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "uncertainty-bad",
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
            "uncertainty-bad.json",
            batch_file(bad),
        )
        self.assertEqual(status, 303, location)
        _, report_page = self.day.follow(location)
        self.assertIn("score", report_page)
        self.assertIn("1.4", report_page)


if __name__ == "__main__":
    unittest.main()
