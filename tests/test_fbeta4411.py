"""F0.5 and F2 per label + macro beside F1.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. F-beta count form (scikit-learn fbeta_score) is
(1+beta^2)TP/((1+beta^2)TP+FP+beta^2 FN); beta=0.5 weights
precision, beta=2 weights recall. Pos TP8 FP1 FN2: F0.5 =
10/11.5 = 0.8696, F2 = 40/49 = 0.8163. Neg TP2 FP2 FN1: F0.5 =
2.5/4.75 = 0.5263, F2 = 10/16 = 0.6250. Macro F0.5 = 0.6979 and
macro F2 = 0.7207 over 2 labels. Rare undefined, never 0; a
one-sided label is a real 0 and stays in the macro. Empty macro
undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class FBetaTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        per = {entry["label"]: entry for entry in row["per_label"]}
        self.assertAlmostEqual(per["pos"]["f0_5"], 10 / 11.5, places=10)
        self.assertAlmostEqual(per["pos"]["f2"], 40 / 49, places=10)
        self.assertAlmostEqual(per["neg"]["f0_5"], 2.5 / 4.75, places=10)
        self.assertAlmostEqual(per["neg"]["f2"], 0.625, places=10)
        self.assertIsNone(per["rare"]["f0_5"])
        self.assertIsNone(per["rare"]["f2"])
        self.assertAlmostEqual(
            row["macro_f0_5"], (10 / 11.5 + 2.5 / 4.75) / 2, places=10
        )
        self.assertAlmostEqual(row["macro_f2"], (40 / 49 + 0.625) / 2, places=10)
        self.assertEqual(row["macro_f0_5_labels"], 2)
        self.assertEqual(row["macro_f2_labels"], 2)
        csv_text = confusion_csv(report)
        header = csv_text.splitlines()[0]
        for column in ("f0_5", "macro_f0_5", "f2", "macro_f2"):
            self.assertIn(column, header)
        for value in ("0.8696", "0.8163", "0.6979", "0.7207"):
            self.assertIn(value, csv_text)

    def test_undefined_and_one_sided_edges(self) -> None:
        one_sided = confusion_report(
            ["pos", "neg", "rare"],
            [(1, "Sara")],
            answers([("pos", "neg"), ("neg", "neg")]),
        )
        row = one_sided["labelers"][0]
        per = {entry["label"]: entry for entry in row["per_label"]}
        # pos predicted once, never final: real 0 in both, in macro.
        self.assertEqual(per["pos"]["f0_5"], 0.0)
        self.assertEqual(per["pos"]["f2"], 0.0)
        self.assertEqual(row["macro_f0_5_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["macro_f0_5"])
        self.assertIsNone(row["macro_f2"])
        self.assertEqual(row["macro_f0_5_labels"], 0)
        self.assertEqual(row["macro_f2_labels"], 0)


if __name__ == "__main__":
    unittest.main()
