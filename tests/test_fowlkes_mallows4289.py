"""Fowlkes-Mallows index beside Jaccard, hand-calculated.

Finals: pos 9 (8 predicted pos, 1 predicted neg), neg 4 (2
predicted pos, 2 predicted neg), rare neither predicted nor final.
Fowlkes-Mallows (Fowlkes & Mallows 1983; scikit-learn
fowlkes_mallows_score) is the geometric mean of precision and
recall, TP/sqrt((TP+FP)(TP+FN)): pos = 8/sqrt(10*9) = 0.8433,
neg = 2/sqrt(3*4) = 0.5774, macro = (0.843274+0.577350)/2 =
0.7103 over 2 labels; rare is undefined and left out. A one-sided
label scores 0 and stays in the mean; nothing compared is
undefined over 0 labels, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class FowlkesMallowsTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")]
            + [("pos", "neg")] * 2
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        per = {entry["label"]: entry for entry in row["per_label"]}
        self.assertAlmostEqual(per["pos"]["fowlkes_mallows"], 8 / 90**0.5, places=10)
        self.assertAlmostEqual(per["neg"]["fowlkes_mallows"], 2 / 12**0.5, places=10)
        self.assertIsNone(per["rare"]["fowlkes_mallows"])
        self.assertAlmostEqual(
            row["macro_fowlkes_mallows"], (8 / 90**0.5 + 2 / 12**0.5) / 2, places=10
        )
        self.assertEqual(row["macro_fowlkes_mallows_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("fowlkes_mallows", csv_text.splitlines()[0])
        self.assertIn("macro_fowlkes_mallows", csv_text.splitlines()[0])
        self.assertIn("0.8433", csv_text)
        self.assertIn("0.7103", csv_text)

    def test_perfect_one_sided_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(
            perfect["labelers"][0]["macro_fowlkes_mallows"], 1.0, places=10
        )
        one_sided = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "pos")]),
        )
        row = one_sided["labelers"][0]
        # pos: TP1 FP0 FN1 -> 1/sqrt(2); neg: TP0 FP1 FN0 -> 0, stays in.
        self.assertAlmostEqual(
            row["macro_fowlkes_mallows"], (1 / 2**0.5) / 2, places=10
        )
        self.assertEqual(row["macro_fowlkes_mallows_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["macro_fowlkes_mallows"])
        self.assertEqual(empty["labelers"][0]["macro_fowlkes_mallows_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
