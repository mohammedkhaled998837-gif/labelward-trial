"""Median assignments per label, hand-calculated first.

Same fixture as the per-label breakdown test: assignments on
included tasks are positive 6, negative 4, neutral 1, spam 0,
sorted 0/1/4/6, so the median assignments per label is
(1+4)/2 = 2.50 beside the median label rate 0.2000. Every
label in the label set weighs equally, including spam's real
zero; this differs from the median label rate, where undefined
labels stay out.

Odd case by hand: tasks [a,a], [b,b], [c,d] give assignments
a 2, b 2, c 1, d 1 sorted 1/1/2/2, median (1+2)/2 = 1.50.
Labels with no included task all sit at a real zero, median
0.00; no labels at all is undefined, never 0. No typical
assignments-per-label count is invented.
"""

import csv
import io
import unittest

from labelward.label_agreement import label_agreement_report
from tests.test_label_agreement3021 import LabelAgreementTest


class MedianLabelAssignmentsTest(unittest.TestCase):
    def test_even_odd_zero_and_empty_are_hand_calculated(self) -> None:
        report = label_agreement_report(
            ["a", "b", "c", "d"], [["a", "a"], ["b", "b"], ["c", "d"]], 0, 0
        )
        self.assertEqual(report["median_label_assignments"], 1.5)
        zero = label_agreement_report(["a", "b"], [], 0, 0)
        self.assertEqual(zero["median_label_assignments"], 0.0)
        empty = label_agreement_report([], [], 0, 0)
        self.assertIsNone(empty["median_label_assignments"])


class MedianLabelAssignmentsScreenTest(LabelAgreementTest):
    def test_median_beside_median_rate_screen_print_and_csv(self) -> None:
        batch_id = self.import_batch()
        report = self.store.label_agreement(batch_id)
        self.assertEqual(report["median_label_assignments"], 2.5)
        self.assertEqual(report["median_label_rate"], 0.2)

        status, page = self.day.get(f"/batch/{batch_id}/label-agreement")
        self.assertEqual(status, 200)
        self.assertIn("Median assignments per label", page)
        self.assertIn("2.50", page)

        status, page = self.day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        self.assertIn("Median assignments per label", page)
        self.assertIn("2.50", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row["median_label_assignments"], "2.50")
            self.assertEqual(row["median_label_rate"], "0.2000")


if __name__ == "__main__":
    unittest.main()
