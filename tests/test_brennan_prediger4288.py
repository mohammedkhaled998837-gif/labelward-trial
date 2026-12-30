"""Brennan-Prediger beside kappa/pi: hand po=4/6, q=3, BP=1/2.

Batch label set {x, y, z} with z never used: q counts possible
categories, so chance agreement is 1/3 and
BP = (2/3 - 1/3) / (1 - 1/3) = 0.5, beside kappa 1/3 and pi 1/4
for the same pairs.
"""

import json
import unittest

from labelward import metrics
from labelward.pair_matrix import pair_matrix_csv, pair_matrix_report
from tests.http_helper import HttpDay

PAIRS = [("x", "x")] * 3 + [("y", "y")] + [("x", "y")] * 2


class BrennanPrediger4288Test(unittest.TestCase):
    def test_hand_example_counts_unused_category(self) -> None:
        self.assertAlmostEqual(metrics.brennan_prediger(PAIRS, 3), 0.5, places=12)
        # q=2 reduces to 2*po - 1 = 1/3 for the same pairs.
        self.assertAlmostEqual(metrics.brennan_prediger(PAIRS, 2), 1 / 3, places=12)
        self.assertAlmostEqual(metrics.cohens_kappa(PAIRS), 1 / 3, places=12)
        self.assertAlmostEqual(metrics.scotts_pi(PAIRS), 0.25, places=12)

    def test_undefined_named(self) -> None:
        self.assertIsNone(metrics.brennan_prediger([], 3))
        self.assertIsNone(metrics.brennan_prediger(PAIRS, 1))
        self.assertIsNone(metrics.brennan_prediger([(None, "x")], 3))

    def test_csv_carries_coefficient(self) -> None:
        quality = {
            "per_labeler": [{"name": "Sara"}, {"name": "Omar"}],
            "pairwise": [
                {
                    "labeler_a": "Sara",
                    "labeler_b": "Omar",
                    "compared": 6,
                    "agreed": 4,
                    "disagreed": 2,
                    "raw_agreement": 4 / 6,
                    "kappa": 1 / 3,
                    "scotts_pi": 0.25,
                    "brennan_prediger": 0.5,
                    "gwet_ac1": 4 / 7,
                    "confusion": [],
                    "pair_counts": [],
                }
            ],
        }
        csv_text = pair_matrix_csv(pair_matrix_report(quality))
        self.assertIn("brennan_prediger", csv_text.splitlines()[0])
        self.assertIn("0.5000", csv_text)


class BrennanPredigerScreen4288Test(unittest.TestCase):
    def test_screen_print_csv_show_half(self) -> None:
        day = HttpDay()
        try:
            tasks = [
                {
                    "id": f"T{no}",
                    "data": {"text": f"message {no}"},
                    "annotations": [
                        {
                            "id": no * 100 + who,
                            "result": [
                                {
                                    "id": f"r{no}-{who}",
                                    "from_name": "sentiment",
                                    "to_name": "text",
                                    "type": "choices",
                                    "value": {"choices": [label]},
                                }
                            ],
                            "was_cancelled": False,
                            "completed_by": who,
                        }
                        for who, label in [(11, a), (12, b)]
                    ],
                    "predictions": [],
                }
                for no, (a, b) in enumerate(PAIRS, start=1)
            ]
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "bp-batch",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "x\ny\nz",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "",
                    "annotator_map": "11=Sara\n12=Omar",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "bp.json",
                json.dumps(tasks).encode(),
            )
            self.assertEqual(status, 303, location)
            batch_id = day.store.list_batches()[0]["id"]
            for path in (
                f"/batch/{batch_id}/pairs",
                f"/batch/{batch_id}/pairs/print",
                f"/batch/{batch_id}/pairs.csv",
            ):
                code, body = day.get(path)
                self.assertEqual(code, 200, path)
                self.assertIn("0.5000", body, path)
            code, body = day.get(f"/batch/{batch_id}/pairs")
            self.assertIn("Brennan-Prediger", body)
            self.assertIn("001316448104100307", body)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
