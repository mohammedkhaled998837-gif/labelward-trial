"""Diagnostic odds ratio per label + macro beside likelihood ratios.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. DOR = (TP*TN)/(FP*FN) = LR+/LR- (Glas et al. 2003):
pos TP8 FP1 FN2 TN2 -> 16/2 = 8.0; neg TP2 FP2 FN1 TN8 -> 16/2
= 8.0; macro 8.0 over 2 labels. Rare undefined. Perfect labelling
has FP=FN=0, so DOR undefined, never an invented infinity or a
continuity correction. All-wrong has TP=TN=0, FP=FN=2, DOR a real
0.0. Empty macro undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class DiagnosticOddsRatioTest(unittest.TestCase):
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
        self.assertAlmostEqual(per["pos"]["diagnostic_odds_ratio"], 8.0, places=10)
        self.assertAlmostEqual(per["neg"]["diagnostic_odds_ratio"], 8.0, places=10)
        self.assertIsNone(per["rare"]["diagnostic_odds_ratio"])
        self.assertAlmostEqual(row["macro_diagnostic_odds_ratio"], 8.0, places=10)
        self.assertEqual(row["macro_diagnostic_odds_ratio_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("diagnostic_odds_ratio", csv_text.splitlines()[0])
        self.assertIn("macro_diagnostic_odds_ratio", csv_text.splitlines()[0])
        self.assertIn("8.0000", csv_text)

    def test_undefined_edges(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        per = {entry["label"]: entry for entry in perfect["labelers"][0]["per_label"]}
        self.assertIsNone(per["pos"]["diagnostic_odds_ratio"])
        self.assertIsNone(per["neg"]["diagnostic_odds_ratio"])
        flipped = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "neg")] * 2 + [("neg", "pos")] * 2),
        )
        per = {entry["label"]: entry for entry in flipped["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["diagnostic_odds_ratio"], 0.0, places=10)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["macro_diagnostic_odds_ratio"])
        self.assertEqual(row["macro_diagnostic_odds_ratio_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
