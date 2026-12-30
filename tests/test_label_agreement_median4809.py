"""Median per-label agreement rate, hand-calculated first.

Same fixture as the per-label breakdown test: rates positive
4/(4+4) = 0.5000, negative 1/(1+4) = 0.2000, neutral
0/(0+2) = 0.0000, spam undefined and out of the median.
Defined rates sorted 0.0000/0.2000/0.5000, so the median label
rate is 0.2000 beside the overall pair rate 5/10 = 0.5000:
each defined label weighs equally, however many pairs touch it.

Even case by hand: tasks [a,a], [b,b], [c,d] give rates
a 1, b 1, c 0, d 0, sorted 0/0/1/1, median (0+1)/2 = 0.5000.
No included task: every rate undefined, median undefined.
"""

import csv
import io
import unittest

from labelward.label_agreement import label_agreement_report
from tests.test_label_agreement3021 import LabelAgreementTest


class MedianLabelRateTest(unittest.TestCase):
    def test_even_count_and_empty_are_hand_calculated(self) -> None:
        report = label_agreement_report(
            ["a", "b", "c", "d"], [["a", "a"], ["b", "b"], ["c", "d"]], 0, 0
        )
        self.assertEqual(report["median_label_rate"], 0.5)
        empty = label_agreement_report(["a", "b"], [], 0, 0)
        self.assertIsNone(empty["median_label_rate"])
        self.assertIsNone(empty["overall_rate"])


class MedianLabelRateScreenTest(LabelAgreementTest):
    def test_median_beside_overall_screen_print_and_csv(self) -> None:
        batch_id = self.import_batch()
        report = self.store.label_agreement(batch_id)
        self.assertEqual(report["overall_rate"], 0.5)
        self.assertEqual(report["median_label_rate"], 0.2)

        status, page = self.day.get(f"/batch/{batch_id}/label-agreement")
        self.assertEqual(status, 200)
        self.assertIn("Median label rate", page)
        self.assertIn("0.2000", page)

        status, page = self.day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        self.assertIn("Median label rate", page)
        self.assertIn("0.2000", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row["median_label_rate"], "0.2000")
            self.assertEqual(row["overall_rate"], "0.5000")


if __name__ == "__main__":
    unittest.main()
