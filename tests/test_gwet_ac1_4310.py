"""Gwet AC1 beside kappa/pi/BP: hand po=4/6, q=3, AC1=4/7.

Batch label set {x, y, z} with z never used. Marginals A x5 y1,
B x3 y3, so pi_x=2/3, pi_y=1/3, pi_z=0 and
pe = (2/3*1/3 + 1/3*2/3 + 0) / (3-1) = 2/9.
AC1 = (2/3 - 2/9) / (1 - 2/9) = 4/7 = 0.5714, beside kappa 1/3,
Scott's pi 1/4 and Brennan-Prediger 1/2 for the same pairs.
"""

import json
import unittest

from labelward import metrics
from labelward.pair_matrix import pair_matrix_csv, pair_matrix_report
from tests.http_helper import HttpDay

PAIRS = [("x", "x")] * 3 + [("y", "y")] + [("x", "y")] * 2


class GwetAc14310Test(unittest.TestCase):
    def test_hand_example_counts_unused_category(self) -> None:
        self.assertAlmostEqual(metrics.gwet_ac1(PAIRS, 3), 4 / 7, places=12)
        self.assertAlmostEqual(metrics.cohens_kappa(PAIRS), 1 / 3, places=12)
        self.assertAlmostEqual(metrics.scotts_pi(PAIRS), 0.25, places=12)
        self.assertAlmostEqual(metrics.brennan_prediger(PAIRS, 3), 0.5, places=12)

    def test_all_same_label_is_real_one(self) -> None:
        # pi=(1,0,0), pe=0, po=1: AC1=1 is measured, kappa undefined.
        pairs = [("x", "x")] * 4
        self.assertAlmostEqual(metrics.gwet_ac1(pairs, 3), 1.0, places=12)
        self.assertIsNone(metrics.cohens_kappa(pairs))

    def test_undefined_named(self) -> None:
        self.assertIsNone(metrics.gwet_ac1([], 3))
        self.assertIsNone(metrics.gwet_ac1(PAIRS, 1))
        self.assertIsNone(metrics.gwet_ac1([(None, "x")], 3))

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
        self.assertIn("gwet_ac1", csv_text.splitlines()[0])
        self.assertIn("0.5714", csv_text)


class GwetAc1Screen4310Test(unittest.TestCase):
    def test_screen_print_csv_show_four_sevenths(self) -> None:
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
                    "batch_name": "ac1-batch",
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
                "ac1.json",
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
                self.assertIn("0.5714", body, path)
            code, body = day.get(f"/batch/{batch_id}/pairs")
            self.assertIn("Gwet", body)
            self.assertIn("000711006X126600", body)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
