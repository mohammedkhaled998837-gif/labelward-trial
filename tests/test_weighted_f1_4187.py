"""Weighted F1 beside macro F1, hand-calculated.

Finals: pos 9 (8 predicted pos, 1 predicted neg), neg 3 (1
predicted pos, 2 predicted neg). F1 pos = 16/(16+1+1) = 8/9,
F1 neg = 4/(4+1+1) = 2/3. Weighted F1 (scikit-learn f1_score
average='weighted', each label weighted by its support) =
(9*8/9 + 3*2/3) / 12 = 10/12 = 0.8333, while macro F1 =
(8/9 + 2/3) / 2 = 7/9 = 0.7778. A label with no support carries
weight 0; nothing compared is undefined, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedF1Test(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")]
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["macro_f1"], 7 / 9, places=10)
        self.assertAlmostEqual(row["weighted_f1"], 10 / 12, places=10)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_f1", csv_text.splitlines()[0])
        self.assertIn("0.8333", csv_text)

    def test_perfect_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(perfect["labelers"][0]["weighted_f1"], 1.0, places=10)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["weighted_f1"])
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
