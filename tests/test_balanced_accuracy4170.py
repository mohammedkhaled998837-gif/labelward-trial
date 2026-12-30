"""Balanced accuracy beside accuracy, hand-calculated.

Finals: pos 9 (8 predicted pos, 1 predicted neg), neg 1 (predicted
pos). Accuracy = 8/10 = 0.8000 hides never finding neg. Recall pos
= 8/9, recall neg = 0/1 = 0; balanced accuracy (macro recall over
labels with support, scikit-learn balanced_accuracy_score) =
(8/9 + 0) / 2 = 4/9 = 0.4444. A label with no support is excluded
and the averaged label count is shown; nothing compared is
undefined, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class BalancedAccuracyTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = [("pos", "pos")] * 8 + [("neg", "pos"), ("pos", "neg")]
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["accuracy"], 0.8, places=10)
        self.assertAlmostEqual(row["balanced_accuracy"], 4 / 9, places=10)
        self.assertEqual(row["balanced_accuracy_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("balanced_accuracy", csv_text.splitlines()[0])
        self.assertIn("0.4444", csv_text)

    def test_perfect_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(
            perfect["labelers"][0]["balanced_accuracy"], 1.0, places=10
        )
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["balanced_accuracy"])
        self.assertEqual(empty["labelers"][0]["balanced_accuracy_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
