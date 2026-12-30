"""Scott's pi beside kappa: hand example po=4/6, pooled pe=5/9, pi=1/4."""

import unittest

from labelward import metrics
from labelward.pair_matrix import pair_matrix_csv, pair_matrix_report

PAIRS = [("x", "x")] * 3 + [("y", "y")] + [("x", "y")] * 2


class ScottsPi4118Test(unittest.TestCase):
    def test_hand_example_differs_from_kappa(self) -> None:
        self.assertAlmostEqual(metrics.scotts_pi(PAIRS), 0.25, places=12)
        self.assertAlmostEqual(metrics.cohens_kappa(PAIRS), 1 / 3, places=12)

    def test_undefined_named(self) -> None:
        self.assertIsNone(metrics.scotts_pi([]))
        self.assertIsNone(metrics.scotts_pi([("x", "x"), ("x", "x")]))
        self.assertIsNone(metrics.scotts_pi([(None, "x")]))

    def test_csv_carries_pi(self) -> None:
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
        self.assertIn("scotts_pi", csv_text.splitlines()[0])
        self.assertIn("0.2500", csv_text)


if __name__ == "__main__":
    unittest.main()
