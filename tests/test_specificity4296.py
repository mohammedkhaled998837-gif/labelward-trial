"""Specificity per label + macro beside balanced accuracy, by hand.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. Specificity (Altman & Bland, BMJ 1994,
doi:10.1136/bmj.308.6943.1552) is TN/(TN+FP) for that label:
pos TP8 FP1 FN2 TN2 -> 2/3 = 0.6667; neg TP2 FP2 FN1 TN8 ->
8/10 = 0.8000; macro = (2/3 + 0.8)/2 = 0.7333 over 2 labels.
Rare is undefined and left out, never scored 1 for absence.
Nothing compared is undefined over 0 labels, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class SpecificityTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        per = {entry["label"]: entry for entry in row["per_label"]}
        self.assertEqual(per["pos"]["true_negative"], 2)
        self.assertEqual(per["neg"]["true_negative"], 8)
        self.assertAlmostEqual(per["pos"]["specificity"], 2 / 3, places=10)
        self.assertAlmostEqual(per["neg"]["specificity"], 0.8, places=10)
        self.assertIsNone(per["rare"]["specificity"])
        self.assertAlmostEqual(row["macro_specificity"], (2 / 3 + 0.8) / 2, places=10)
        self.assertEqual(row["macro_specificity_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("specificity", csv_text.splitlines()[0])
        self.assertIn("macro_specificity", csv_text.splitlines()[0])
        self.assertIn("0.6667", csv_text)
        self.assertIn("0.7333", csv_text)

    def test_perfect_no_negatives_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(
            perfect["labelers"][0]["macro_specificity"], 1.0, places=10
        )
        # Every final is pos and all predicted pos: pos has no final
        # negatives (TN+FP=0) so its specificity is undefined, and
        # neg was neither predicted nor final, also undefined.
        one_label = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3),
        )
        row = one_label["labelers"][0]
        self.assertIsNone(row["macro_specificity"])
        self.assertEqual(row["macro_specificity_labels"], 0)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["macro_specificity"])
        self.assertEqual(empty["labelers"][0]["macro_specificity_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
