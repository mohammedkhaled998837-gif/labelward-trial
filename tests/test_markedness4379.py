"""Markedness per label + macro beside Youden's J.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare neither predicted nor final;
total 13. Markedness = precision + negative predictive value - 1
(Powers 2011), the dual of Youden's J: pos precision 8/9 and NPV
2/(2+2) = 1/2, so 8/9 + 1/2 - 1 = 7/18 = 0.3889; neg precision
2/4 = 1/2 and NPV 8/(8+1) = 8/9, so 1/2 + 8/9 - 1 = 7/18 =
0.3889; macro 7/18 over 2 labels. Rare undefined, never 0.
Perfect labelling is a real 1.0; all flipped is a real -1.0.
Empty macro undefined over 0 labels.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class MarkednessTest(unittest.TestCase):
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
        self.assertAlmostEqual(per["pos"]["markedness"], 7 / 18, places=10)
        self.assertAlmostEqual(per["neg"]["markedness"], 7 / 18, places=10)
        self.assertIsNone(per["rare"]["markedness"])
        self.assertAlmostEqual(row["macro_markedness"], 7 / 18, places=10)
        self.assertEqual(row["macro_markedness_labels"], 2)
        csv_text = confusion_csv(report)
        self.assertIn("markedness", csv_text.splitlines()[0])
        self.assertIn("macro_markedness", csv_text.splitlines()[0])
        self.assertIn("0.3889", csv_text)

    def test_undefined_edges(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        per = {entry["label"]: entry for entry in perfect["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["markedness"], 1.0, places=10)
        self.assertAlmostEqual(per["neg"]["markedness"], 1.0, places=10)
        flipped = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "neg")] * 2 + [("neg", "pos")] * 2),
        )
        per = {entry["label"]: entry for entry in flipped["labelers"][0]["per_label"]}
        self.assertAlmostEqual(per["pos"]["markedness"], -1.0, places=10)
        self.assertAlmostEqual(per["neg"]["markedness"], -1.0, places=10)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        row = empty["labelers"][0]
        self.assertIsNone(row["macro_markedness"])
        self.assertEqual(row["macro_markedness_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
