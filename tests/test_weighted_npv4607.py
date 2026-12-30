"""Weighted negative predictive value beside macro NPV.

Worked example: finals pos 10 (8 predicted pos, 2 predicted neg),
neg 3 (1 predicted pos, 2 predicted neg), rare absent; total 13.
NPV pos: TN 2, FN 2, so 1/2. NPV neg: TN 8, FN 1, so 8/9.
Weighted by support: (10 * 1/2 + 3 * 8/9) / 13 = 23/39 = 0.5897
over 2 supported labels, beside macro NPV 25/36 = 0.6944.

A supported label predicted for every task has TN+FN 0, so its NPV
is undefined and the weighted value is undefined rather than a
silent 0. Empty is undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedNpvTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        weighted = row["weighted_negative_predictive_value"]
        macro = row["macro_negative_predictive_value"]
        assert weighted is not None and macro is not None
        self.assertAlmostEqual(weighted, 23 / 39, places=10)
        self.assertEqual(row["weighted_negative_predictive_value_labels"], 2)
        self.assertAlmostEqual(macro, 25 / 36, places=10)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_negative_predictive_value", csv_text.splitlines()[0])
        self.assertIn("0.5897", csv_text)

    def test_undefined_edges(self) -> None:
        # Every task predicted pos: pos NPV has TN+FN 0, undefined,
        # so weighted NPV is undefined, not a silent 0 or 1.
        single = confusion_report(
            ["pos", "neg"], [(1, "Sara")], answers([("pos", "pos")] * 3)
        )
        row = single["labelers"][0]
        self.assertIsNone(row["weighted_negative_predictive_value"])
        self.assertEqual(row["weighted_negative_predictive_value_labels"], 1)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["weighted_negative_predictive_value"])
        self.assertEqual(row["weighted_negative_predictive_value_labels"], 0)


if __name__ == "__main__":
    unittest.main()
