"""Weighted precision beside macro precision.

Worked example: finals pos 10 (8 predicted pos, 2 predicted neg),
neg 3 (1 predicted pos, 2 predicted neg), rare absent; total 13.
Precision pos 8/9, neg 2/4 = 1/2. Weighted by support
(scikit-learn precision_score average='weighted'):
(10 * 8/9 + 3 * 1/2) / 13 = (80/9 + 3/2) / 13 = 187/234
= 0.7991 over 2 supported labels, beside macro 25/36 = 0.6944.

A supported label that is never predicted has undefined precision,
so weighted precision is undefined rather than scoring it 0.
Empty is undefined over 0 supported labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedPrecisionTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["weighted_precision"], 187 / 234, places=10)
        self.assertEqual(row["weighted_precision_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_precision", csv_text.splitlines()[0])
        self.assertIn("0.7991", csv_text)

    def test_undefined_edges(self) -> None:
        # neg final twice, never predicted: precision undefined, so
        # weighted precision is undefined, not a silent 0 for neg.
        missed = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3 + [("pos", "neg")] * 2),
        )
        row = missed["labelers"][0]
        self.assertIsNone(row["weighted_precision"])
        self.assertEqual(row["weighted_precision_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["weighted_precision"])
        self.assertEqual(row["weighted_precision_labels"], 0)


if __name__ == "__main__":
    unittest.main()
