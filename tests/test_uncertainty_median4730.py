"""Median scored confidence beside the uncertainty queue counts.

Hand-calculated first (sheet 4730): deciding confidences
0.42, 0.55, 0.90, 0.55 sort to 0.42, 0.55, 0.55, 0.90, so the
median is (0.55 + 0.55) / 2 = 0.5500. Odd case 0.20, 0.90, 0.40
sorts to 0.20, 0.40, 0.90, median 0.40. No scored task leaves
the median undefined, never 0. No-score and no-prediction tasks
stay out of the median.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.uncertainty import TaskPrediction, uncertainty_report
from tests.http_helper import HttpDay
from tests.test_uncertainty2976 import PREDICTIONS, batch_file


def task(ext: str, confidence: str | None, has: bool = True) -> TaskPrediction:
    return {
        "item_id": 1,
        "external_id": ext,
        "text": ext,
        "predicted_label": "positive",
        "model_version": "m1",
        "confidence": None if confidence is None else Decimal(confidence),
        "has_prediction": has,
    }


class UncertaintyMedianTest(unittest.TestCase):
    def test_median_unit_cases(self) -> None:
        odd = uncertainty_report(
            [task("A", "0.20"), task("B", "0.90"), task("C", "0.40")],
            Decimal("0.60"),
        )
        self.assertEqual(odd["median_confidence"], Decimal("0.40"))
        even = uncertainty_report(
            [task("A", "0.10"), task("B", "0.30")], Decimal("0.60")
        )
        self.assertEqual(even["median_confidence"], Decimal("0.20"))
        empty = uncertainty_report(
            [task("A", None), task("B", None, has=False)], Decimal("0.60")
        )
        self.assertIsNone(empty["median_confidence"])
        self.assertEqual(empty["scored"], 0)

    def test_screen_print_csv(self) -> None:
        day = HttpDay()
        try:
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "uncertainty-median-batch",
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
            batch_id = day.store.list_batches()[0]["id"]
            report = day.store.uncertainty_queue(batch_id, "0.60")
            self.assertEqual(report["median_confidence"], Decimal("0.55"))
            status, page = day.get(f"/batch/{batch_id}/uncertainty?threshold=0.60")
            self.assertEqual(status, 200)
            self.assertIn("median scored confidence 0.5500", page)
            status, page = day.get(
                f"/batch/{batch_id}/uncertainty/print?threshold=0.60"
            )
            self.assertEqual(status, 200)
            self.assertIn("median scored confidence 0.5500", page)
            status, body = day.get(f"/batch/{batch_id}/uncertainty.csv?threshold=0.60")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(body)))
            self.assertEqual(
                [r["median_confidence"] for r in rows],
                ["0.5500", "0.5500", "0.5500"],
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
