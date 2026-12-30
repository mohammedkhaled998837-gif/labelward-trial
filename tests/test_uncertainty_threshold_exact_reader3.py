"""Uncertainty threshold carried exactly to CSV and print.

Worked example: U1 confidence 0.12348, U2 confidence 0.10.
Threshold typed 0.1234567: U2 is below (0.10 < 0.1234567) and
U1 is above (0.12348 > 0.1234567), so the queue is U2 only,
1 of 2 below. Rounding the threshold to four places gives
0.1235, which would also queue U1 (0.12348 < 0.1235) — a
different queue from the one the lead chose. Screen counts,
CSV/print links, and the CSV threshold column must carry
0.1234567 exactly.
"""

import csv
import io
import json
import unittest
from decimal import Decimal

from labelward.store_common import StoreError
from labelward.uncertainty import exact_threshold_text
from tests.http_helper import HttpDay


def batch_file() -> bytes:
    tasks = []
    for ext, score in (("U1", 0.12348), ("U2", 0.10)):
        tasks.append(
            {
                "id": ext,
                "data": {"text": f"message {ext}"},
                "annotations": [],
                "predictions": [
                    {
                        "model_version": "m1",
                        "score": score,
                        "result": [
                            {
                                "type": "choices",
                                "value": {"choices": ["positive"]},
                            }
                        ],
                    }
                ],
            }
        )
    return json.dumps(tasks).encode()


class UncertaintyThresholdExactReader3Test(unittest.TestCase):
    def test_threshold_carried_exactly(self) -> None:
        day = HttpDay()
        try:
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "uncertainty-exact",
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
                batch_file(),
            )
            self.assertEqual(status, 303, location)
            batch_id = day.store.list_batches()[0]["id"]
            status, page = day.get(f"/batch/{batch_id}/uncertainty?threshold=0.1234567")
            self.assertEqual(status, 200)
            self.assertIn("1 of 2 task(s) below 0.1234567", page)
            self.assertIn("uncertainty.csv?threshold=0.1234567", page)
            self.assertIn("uncertainty/print?threshold=0.1234567", page)
            status, body = day.get(
                f"/batch/{batch_id}/uncertainty.csv?threshold=0.1234567"
            )
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(body)))
            self.assertEqual([r["external_id"] for r in rows], ["U2"])
            self.assertEqual(rows[0]["threshold"], "0.1234567")
        finally:
            day.close()

    def test_non_finite_threshold_refused_by_name(self) -> None:
        # A threshold is a finite number in (0, 1]; Infinity and
        # NaN have no decimal places to carry exactly, so they are
        # refused by name instead of crashing on the exponent.
        for text in ("Infinity", "-Infinity", "NaN"):
            with self.assertRaises(StoreError):
                exact_threshold_text(Decimal(text))
        self.assertEqual(exact_threshold_text(Decimal("0.5")), "0.5000")
        self.assertEqual(exact_threshold_text(Decimal("0.1234567")), "0.1234567")


if __name__ == "__main__":
    unittest.main()
