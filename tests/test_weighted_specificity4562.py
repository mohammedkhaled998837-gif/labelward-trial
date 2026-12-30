"""Weighted specificity beside macro specificity.

Worked example: finals pos 10 (8 predicted pos, 2 predicted neg),
neg 3 (1 predicted pos, 2 predicted neg), rare absent; total 13.
Specificity pos: TN 2, FP 1, so 2/3. Specificity neg: TN 8,
FP 2, so 8/10. Weighted by support:
(10 * 2/3 + 3 * 8/10) / 13 = 136/195 = 0.6974 over 2 supported
labels, beside macro specificity 11/15 = 0.7333.

A single supported label has no final negatives, so its
specificity is undefined and the weighted value is undefined
rather than scoring it 0. Empty is undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(
    pairs: list[tuple[str, str]],
) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class WeightedSpecificityTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        weighted = row["weighted_specificity"]
        macro = row["macro_specificity"]
        assert weighted is not None and macro is not None
        self.assertAlmostEqual(weighted, 136 / 195, places=10)
        self.assertEqual(row["weighted_specificity_labels"], 2)
        self.assertAlmostEqual(macro, 11 / 15, places=10)
        csv_text = confusion_csv(report)
        self.assertIn("weighted_specificity", csv_text.splitlines()[0])
        self.assertIn("0.6974", csv_text)

    def test_undefined_edges(self) -> None:
        # Only pos finals: no final negatives, specificity undefined,
        # so weighted specificity is undefined, not a silent 0 or 1.
        single = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3 + [("neg", "pos")]),
        )
        row = single["labelers"][0]
        self.assertIsNone(row["weighted_specificity"])
        self.assertEqual(row["weighted_specificity_labels"], 1)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["weighted_specificity"])
        self.assertEqual(row["weighted_specificity_labels"], 0)


if __name__ == "__main__":
    unittest.main()
