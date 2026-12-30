"""Macro precision beside balanced accuracy (macro recall).

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. Precision pos 8/9, neg 2/4 = 1/2, rare undefined (never
predicted, never scored 0), so macro precision is the mean of the
defined values (8/9 + 1/2) / 2 = 25/36 = 0.6944 over 2 labels
(scikit-learn precision_score average='macro'). Perfect labelling
is a real 1.0; a label predicted but never final scores a real 0
and stays in the mean. Empty macro undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class MacroPrecisionTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["macro_precision"], 25 / 36, places=10)
        self.assertEqual(row["macro_precision_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("macro_precision", csv_text.splitlines()[0])
        self.assertIn("0.6944", csv_text)

    def test_undefined_edges(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        row = perfect["labelers"][0]
        self.assertAlmostEqual(row["macro_precision"], 1.0, places=10)
        self.assertEqual(row["macro_precision_labels"], 2)
        # rare predicted once, never final: precision a real 0, in mean.
        stray = confusion_report(
            ["pos", "rare"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 3 + [("rare", "pos")]),
        )
        row = stray["labelers"][0]
        self.assertAlmostEqual(row["macro_precision"], 0.5, places=10)
        self.assertEqual(row["macro_precision_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["macro_precision"])
        self.assertEqual(row["macro_precision_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
