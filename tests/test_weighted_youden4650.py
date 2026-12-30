"""Weighted Youden's J beside macro Youden's J.

Worked example: finals A 6 (4 predicted A, 2 predicted B),
B 2 (1 predicted A, 1 predicted B), C 2 (1 predicted B,
1 predicted C); total 10.
J for A: recall 2/3, specificity 3/4, so 5/12.
J for B: recall 1/2, specificity 5/8, so 1/8.
J for C: recall 1/2, specificity 1, so 1/2.
Weighted by support: (6 * 5/12 + 2 * 1/8 + 2 * 1/2) / 10
= 0.3750 over 3 supported labels, beside macro 25/72 = 0.3472.

A supported label with no final negatives has undefined
specificity, so its J and the weighted value are undefined
rather than a silent 0. Empty is undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report
from labelward.pages.batches_quality_matrices_summary import confusion_summary


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedYoudenTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("A", "A")] * 4
            + [("B", "A")] * 2
            + [("A", "B"), ("B", "B")]
            + [("B", "C"), ("C", "C")]
        )
        report = confusion_report(["A", "B", "C"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        weighted = row["weighted_youden_j"]
        macro = row["macro_youden_j"]
        assert weighted is not None and macro is not None
        self.assertAlmostEqual(weighted, 0.375, places=10)
        self.assertEqual(row["weighted_youden_j_labels"], 3)
        self.assertAlmostEqual(macro, 25 / 72, places=10)
        summary = confusion_summary(row, "0.6000")
        self.assertIn("weighted", summary)
        self.assertIn("Youden's J 0.3750", summary)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_youden_j", csv_text.splitlines()[0])
        self.assertIn("0.3750", csv_text)

    def test_undefined_edges(self) -> None:
        # Only pos finals: specificity has no final negatives, so
        # J is undefined and weighted J is undefined, not 0 or 1.
        single = confusion_report(
            ["pos", "neg"], [(1, "Sara")], answers([("pos", "pos")] * 3)
        )
        row = single["labelers"][0]
        self.assertIsNone(row["weighted_youden_j"])
        self.assertEqual(row["weighted_youden_j_labels"], 1)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["weighted_youden_j"])
        self.assertEqual(row["weighted_youden_j_labels"], 0)


if __name__ == "__main__":
    unittest.main()
