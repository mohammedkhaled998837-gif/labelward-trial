"""Weighted markedness beside macro markedness.

Worked example: finals A 6 (4 predicted A, 2 predicted B),
B 2 (1 predicted A, 1 predicted B), C 2 (1 predicted B,
1 predicted C); total 10.
Markedness A: precision 4/5, NPV 3/5, so 2/5.
Markedness B: precision 1/4, NPV 5/6, so 1/12.
Markedness C: precision 1, NPV 8/9, so 8/9.
Weighted by support: (6 * 2/5 + 2 * 1/12 + 2 * 8/9) / 10
= 391/900 = 0.4344 over 3 supported labels, beside macro
247/540 = 0.4574.

A supported label never predicted has undefined precision, so
its markedness and the weighted value are undefined rather
than a silent 0. Empty is undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report
from labelward.pages.batches_quality_matrices_summary import confusion_summary


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedMarkednessTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("A", "A")] * 4
            + [("B", "A")] * 2
            + [("A", "B"), ("B", "B")]
            + [("B", "C"), ("C", "C")]
        )
        report = confusion_report(["A", "B", "C"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        weighted = row["weighted_markedness"]
        macro = row["macro_markedness"]
        assert weighted is not None and macro is not None
        self.assertAlmostEqual(weighted, 391 / 900, places=10)
        self.assertEqual(row["weighted_markedness_labels"], 3)
        self.assertAlmostEqual(macro, 247 / 540, places=10)
        summary = confusion_summary(row, "0.6000")
        self.assertIn("weighted\n    markedness 0.4344", summary)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_markedness", csv_text.splitlines()[0])
        self.assertIn("0.4344", csv_text)

    def test_undefined_edges(self) -> None:
        # Supported pos never predicted: precision undefined, so
        # markedness and weighted markedness are undefined.
        single = confusion_report(
            ["pos", "neg"], [(1, "Sara")], answers([("neg", "pos")] * 3)
        )
        row = single["labelers"][0]
        self.assertIsNone(row["weighted_markedness"])
        self.assertEqual(row["weighted_markedness_labels"], 1)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["weighted_markedness"])
        self.assertEqual(row["weighted_markedness_labels"], 0)


if __name__ == "__main__":
    unittest.main()
