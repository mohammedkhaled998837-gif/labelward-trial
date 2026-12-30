"""Negative predictive value per label + macro, by hand.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. Negative predictive value (Altman & Bland, BMJ 1994,
doi:10.1136/bmj.309.6947.102) is TN/(TN+FN) for that label: of
the tasks not predicted as it, how many truly are not it.
pos TN2 FN2 -> 2/4 = 0.5000; neg TN8 FN1 -> 8/9 = 0.8889;
macro = (0.5 + 8/9)/2 = 0.6944 over 2 labels. Rare is undefined
and left out, never scored 1 for absence. Nothing compared is
undefined over 0 labels, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class NegativePredictiveValueTest(unittest.TestCase):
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
        self.assertAlmostEqual(per["pos"]["negative_predictive_value"], 0.5, places=10)
        self.assertAlmostEqual(
            per["neg"]["negative_predictive_value"], 8 / 9, places=10
        )
        self.assertIsNone(per["rare"]["negative_predictive_value"])
        self.assertAlmostEqual(
            row["macro_negative_predictive_value"], (0.5 + 8 / 9) / 2, places=10
        )
        self.assertEqual(row["macro_negative_predictive_value_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("negative_predictive_value", csv_text.splitlines()[0])
        self.assertIn("macro_negative_predictive_value", csv_text.splitlines()[0])
        self.assertIn("0.5000", csv_text)
        self.assertIn("0.8889", csv_text)
        self.assertIn("0.6944", csv_text)

    def test_perfect_no_negative_predictions_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(
            perfect["labelers"][0]["macro_negative_predictive_value"],
            1.0,
            places=10,
        )
        # Every final is pos and all predicted pos: pos has no
        # negative predictions (TN+FN=0) so its NPV is undefined,
        # and neg was neither predicted nor final, also undefined.
        one_label = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3),
        )
        row = one_label["labelers"][0]
        self.assertIsNone(row["macro_negative_predictive_value"])
        self.assertEqual(row["macro_negative_predictive_value_labels"], 0)
        # Every final is pos but none predicted pos: pos NPV is a
        # real 0 (TN0, FN3), not undefined.
        missed = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("neg", "pos")] * 3),
        )
        per = {e["label"]: e for e in missed["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["negative_predictive_value"], 0.0, places=10)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["macro_negative_predictive_value"])
        self.assertEqual(
            empty["labelers"][0]["macro_negative_predictive_value_labels"], 0
        )
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
