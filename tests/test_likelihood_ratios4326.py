"""Likelihood ratios per label + macro beside Youden's J, by hand.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. LR+ = recall/(1-specificity), LR- = (1-recall)/specificity
(Deeks & Altman 2004): pos recall 0.8, specificity 2/3, LR+ 2.4,
LR- 0.3; neg recall 2/3, specificity 0.8, LR+ 3.3333, LR- 0.4167;
macro LR+ 2.8667, LR- 0.3583 over 2 labels. Rare undefined.
Specificity 1 makes LR+ undefined (no invented infinity);
specificity 0 makes LR- undefined. Empty undefined over 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class LikelihoodRatiosTest(unittest.TestCase):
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
        self.assertAlmostEqual(per["pos"]["positive_likelihood_ratio"], 2.4, places=10)
        self.assertAlmostEqual(per["pos"]["negative_likelihood_ratio"], 0.3, places=10)
        self.assertAlmostEqual(
            per["neg"]["positive_likelihood_ratio"], 10 / 3, places=10
        )
        self.assertAlmostEqual(
            per["neg"]["negative_likelihood_ratio"], 5 / 12, places=10
        )
        self.assertIsNone(per["rare"]["positive_likelihood_ratio"])
        self.assertIsNone(per["rare"]["negative_likelihood_ratio"])
        self.assertAlmostEqual(
            row["macro_positive_likelihood_ratio"], (2.4 + 10 / 3) / 2, places=10
        )
        self.assertEqual(row["macro_positive_likelihood_ratio_labels"], 2)
        self.assertAlmostEqual(
            row["macro_negative_likelihood_ratio"], (0.3 + 5 / 12) / 2, places=10
        )
        self.assertEqual(row["macro_negative_likelihood_ratio_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("positive_likelihood_ratio", csv_text.splitlines()[0])
        self.assertIn("negative_likelihood_ratio", csv_text.splitlines()[0])
        self.assertIn("2.4000", csv_text)
        self.assertIn("0.4167", csv_text)

    def test_undefined_edges(self) -> None:
        # Perfect: specificity 1, so LR+ undefined, LR- is real 0.
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        per = {entry["label"]: entry for entry in perfect["labelers"][0]["per_label"]}
        self.assertIsNone(per["pos"]["positive_likelihood_ratio"])
        self.assertAlmostEqual(per["pos"]["negative_likelihood_ratio"], 0.0, places=10)
        # Every final neg predicted pos: pos specificity 0, LR- undefined;
        # pos recall undefined (no support), so both undefined.
        flipped = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "neg")] * 2 + [("neg", "pos")] * 2),
        )
        per = {entry["label"]: entry for entry in flipped["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["positive_likelihood_ratio"], 0.0, places=10)
        self.assertIsNone(per["pos"]["negative_likelihood_ratio"])
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["macro_positive_likelihood_ratio"])
        self.assertEqual(row["macro_positive_likelihood_ratio_labels"], 0)
        self.assertIsNone(row["macro_negative_likelihood_ratio"])
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
