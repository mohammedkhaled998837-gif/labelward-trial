"""Youden's J per label + macro beside specificity, by hand.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. Youden's J (Youden 1950) is recall + specificity - 1:
pos recall 8/10=0.8, specificity 2/3, J = 0.4667; neg recall 2/3,
specificity 8/10=0.8, J = 0.4667; macro J 0.4667 over 2 labels.
Rare is undefined and left out. A label with no support (recall
undefined) or no final negatives (specificity undefined) has no J.
Nothing compared is undefined over 0 labels, never 0.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class YoudenJTest(unittest.TestCase):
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
        self.assertAlmostEqual(per["pos"]["youden_j"], 0.8 + 2 / 3 - 1, places=10)
        self.assertAlmostEqual(per["neg"]["youden_j"], 2 / 3 + 0.8 - 1, places=10)
        self.assertIsNone(per["rare"]["youden_j"])
        self.assertAlmostEqual(row["macro_youden_j"], 0.8 + 2 / 3 - 1, places=10)
        self.assertEqual(row["macro_youden_j_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("youden_j", csv_text.splitlines()[0])
        self.assertIn("macro_youden_j", csv_text.splitlines()[0])
        self.assertIn("0.4667", csv_text)

    def test_perfect_one_sided_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(perfect["labelers"][0]["macro_youden_j"], 1.0, places=10)
        # Every final is pos: pos has no final negatives and neg has
        # no support, so neither label has a J.
        one_label = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3),
        )
        row = one_label["labelers"][0]
        self.assertIsNone(row["macro_youden_j"])
        self.assertEqual(row["macro_youden_j_labels"], 0)
        # Predicted but never final: recall undefined, so J undefined
        # even though specificity is defined.
        predicted_only = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("neg", "pos"), ("pos", "pos")]),
        )
        per = {
            entry["label"]: entry
            for entry in predicted_only["labelers"][0]["per_label"]
        }
        self.assertIsNone(per["neg"]["youden_j"])
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["macro_youden_j"])
        self.assertEqual(empty["labelers"][0]["macro_youden_j_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
