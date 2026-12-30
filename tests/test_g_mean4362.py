"""G-mean beside balanced accuracy, hand-calculated.

Finals: pos 10 (8 predicted pos, 2 predicted neg), neg 3 (1
predicted pos, 2 predicted neg), rare no support. Recall pos =
8/10 = 0.8, recall neg = 2/3; multiclass G-mean (Kubat & Matwin
1997) is the root of the product of per-label recall over labels
with support: sqrt(0.8 * 2/3) = sqrt(0.5333) = 0.7303 over 2
labels, beside balanced accuracy (0.8 + 2/3) / 2 = 0.7333. A
supported label never found gives a real 0; nothing compared is
undefined, never 0.
"""

import math
import unittest

from labelward.confusion import confusion_csv, confusion_report


def answers(pairs: list[tuple[str, str]]) -> list[tuple[int, str, str, str]]:
    return [(1, "Sara", predicted, final) for predicted, final in pairs]


class GMeanTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")] * 2
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertAlmostEqual(row["g_mean"], math.sqrt(0.8 * 2 / 3), places=10)
        self.assertEqual(row["g_mean_labels"], 2)
        self.assertAlmostEqual(row["balanced_accuracy"], (0.8 + 2 / 3) / 2, places=10)
        csv_text = confusion_csv(report)
        self.assertIn("g_mean", csv_text.splitlines()[0])
        self.assertIn("g_mean_labels", csv_text.splitlines()[0])
        self.assertIn("0.7303", csv_text)

    def test_many_labels_do_not_underflow_to_zero(self) -> None:
        # Worked example: 200 labels, each with support 100 and
        # exactly 1 correct, so every recall is 1/100 = 0.01 and
        # the geometric mean of 200 equal recalls is 0.01, not 0.
        labels = [f"label-{index}" for index in range(200)]
        pairs = []
        for index, label in enumerate(labels):
            pairs.append((label, label))
            pairs.extend([(labels[(index + 1) % 200], label)] * 99)
        report = confusion_report(labels, [(1, "Sara")], answers(pairs))
        row = report["labelers"][0]
        self.assertEqual(row["g_mean_labels"], 200)
        self.assertAlmostEqual(row["g_mean"], 0.01, places=10)

    def test_perfect_zero_and_undefined(self) -> None:
        perfect = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos"), ("neg", "neg")]),
        )
        self.assertAlmostEqual(perfect["labelers"][0]["g_mean"], 1.0, places=10)
        missed = confusion_report(
            ["pos", "neg"],
            [(1, "Sara")],
            answers([("pos", "pos")] * 8 + [("pos", "neg")]),
        )
        self.assertAlmostEqual(missed["labelers"][0]["g_mean"], 0.0, places=10)
        self.assertEqual(missed["labelers"][0]["g_mean_labels"], 2)
        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["g_mean"])
        self.assertEqual(empty["labelers"][0]["g_mean_labels"], 0)
        self.assertIn("undefined", confusion_csv(empty))


if __name__ == "__main__":
    unittest.main()
