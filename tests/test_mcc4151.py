"""MCC beside accuracy/macro F1, hand-calculated.

s=6, correct c=4, predicted counts p=(pos 4, neg 2), final counts
t=(pos 4, neg 2): numerator c*s - sum(p_k t_k) = 24 - (16+4) = 4;
denominator sqrt((36-(16+4))*(36-(16+4))) = 16; MCC = 0.2500.
Perfect agreement MCC 1.0000; single label or nothing compared is
undefined, never 0 or 1.
"""

import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class MccTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 3
            + [("neg", "pos")]
            + [("pos", "neg")]
            + [("neg", "neg")]
        )
        report = confusion_report(["pos", "neg"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["mcc"], 0.25, places=10)
        self.assertIn("mcc", confusion_csv(report).splitlines()[0])
        self.assertIn("0.2500", confusion_csv(report))

    def test_perfect_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"], [(1, "Sara")], answers([("pos", "pos"), ("neg", "neg")])
        )
        self.assertAlmostEqual(perfect["labelers"][0]["mcc"], 1.0, places=10)
        single = confusion_report(
            ["pos", "neg"], [(1, "Sara")], answers([("pos", "pos")] * 3)
        )
        self.assertIsNone(single["labelers"][0]["mcc"])
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["mcc"])
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
