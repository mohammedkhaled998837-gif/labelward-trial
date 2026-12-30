"""Prevalence and label bias per label beside markedness.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total compared 13. Prevalence is support/compared and label bias
is predicted/compared (Powers 2011, RP/N and PP/N), with
bias minus prevalence beside them: pos 10/13 = 0.7692, 9/13 =
0.6923, difference -1/13 = -0.0769 (the labeler under-uses pos);
neg 3/13 = 0.2308, 4/13 = 0.3077, difference +1/13 = 0.0769.
Rare is a real 0 for all three, a measured absence in both
marginals. Nothing compared is undefined, never 0. There is no
macro value: the shares sum to 1, so a mean over labels would
always be 1 over the label count and say nothing.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class PrevalenceBiasTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        per = {entry["label"]: entry for entry in report["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["prevalence"], 10 / 13, places=10)
        self.assertAlmostEqual(per["pos"]["label_bias"], 9 / 13, places=10)
        self.assertAlmostEqual(per["pos"]["bias_minus_prevalence"], -1 / 13, places=10)
        self.assertAlmostEqual(per["neg"]["prevalence"], 3 / 13, places=10)
        self.assertAlmostEqual(per["neg"]["label_bias"], 4 / 13, places=10)
        self.assertAlmostEqual(per["neg"]["bias_minus_prevalence"], 1 / 13, places=10)
        self.assertEqual(per["rare"]["prevalence"], 0.0)
        self.assertEqual(per["rare"]["label_bias"], 0.0)
        self.assertEqual(per["rare"]["bias_minus_prevalence"], 0.0)
        csv_text = confusion_csv(report)
        header = csv_text.splitlines()[0]
        self.assertIn("prevalence", header)
        self.assertIn("label_bias", header)
        self.assertIn("bias_minus_prevalence", header)
        self.assertIn("0.7692", csv_text)
        self.assertIn("-0.0769", csv_text)

    def test_undefined_edges(self) -> None:
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        per = {entry["label"]: entry for entry in empty["labelers"][0]["per_label"]}
        self.assertIsNone(per["pos"]["prevalence"])
        self.assertIsNone(per["pos"]["label_bias"])
        self.assertIsNone(per["pos"]["bias_minus_prevalence"])
        self.assertIn("undefined", confusion_csv(empty))
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3 + [("neg", "neg")]),
        )
        per = {entry["label"]: entry for entry in perfect["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["prevalence"], 0.75, places=10)
        self.assertAlmostEqual(per["pos"]["label_bias"], 0.75, places=10)
        self.assertEqual(per["pos"]["bias_minus_prevalence"], 0.0)


if __name__ == "__main__":
    unittest.main()
