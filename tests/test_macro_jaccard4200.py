"""Macro Jaccard beside macro F1, hand-calculated.

Finals: pos 9 (8 predicted pos, 1 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final.
Jaccard (scikit-learn jaccard_score, TP/(TP+FP+FN)) pos =
8/(8+1+1) = 0.8000, neg = 2/(2+1+1) = 0.5000, macro =
(0.8+0.5)/2 = 0.6500 over 2 labels; rare is undefined and left
out. A one-sided label scores 0 and stays in the mean; nothing
compared is undefined over 0 labels, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class MacroJaccardTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")]
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        per = {entry["label"]: entry for entry in row["per_label"]}
        self.assertAlmostEqual(per["pos"]["jaccard"], 0.8, places=10)
        self.assertAlmostEqual(per["neg"]["jaccard"], 0.5, places=10)
        self.assertIsNone(per["rare"]["jaccard"])
        self.assertAlmostEqual(row["macro_jaccard"], 0.65, places=10)
        self.assertEqual(row["macro_jaccard_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("jaccard", csv_text.splitlines()[0])
        self.assertIn("macro_jaccard", csv_text.splitlines()[0])
        self.assertIn("0.6500", csv_text)

    def test_perfect_one_sided_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(perfect["labelers"][0]["macro_jaccard"], 1.0, places=10)
        one_sided = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "pos")]),
        )
        row = one_sided["labelers"][0]
        # pos: TP1 FP0 FN1 -> 1/2; neg: TP0 FP1 FN0 -> 0, stays in.
        self.assertAlmostEqual(row["macro_jaccard"], 0.25, places=10)
        self.assertEqual(row["macro_jaccard_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["macro_jaccard"])
        self.assertEqual(empty["labelers"][0]["macro_jaccard_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
