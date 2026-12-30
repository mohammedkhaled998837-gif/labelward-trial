"""Shannon entropy of the final label distribution (sheet 4180).

Hand-calculated first: counts 2/1/1 of 4 give shares .5/.25/.25, so
H = .5*1 + .25*2 + .25*2 = 1.5000 bits, effective labels
2**1.5 = 2.8284, normalized 1.5/log2(3) = 0.9464. The screen
fixture 5/3/2 of 10 gives H 1.4855, effective 2.8001, normalized
0.9372. No finals: undefined, never 0. One label present: H 0.0000
and effective 1.0000 are true, normalized undefined.
"""

import csv
import io
import unittest
import urllib.parse
from typing import cast

from labelward.balance import balance_csv, balance_report
from labelward.store_quality_types import QualityReportRow
from tests.http_helper import HttpDay
from tests.test_balance2918 import balance_file


def report_for(counts: dict[str, int]) -> dict[str, object]:
    quality = cast(
        QualityReportRow,
        {"per_label_final": counts, "final_box_counts_by_label": None},
    )
    return dict(balance_report(quality, None))


class BalanceEntropyUnitTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertEqual(report["labels_present"], 3)
        self.assertAlmostEqual(cast(float, report["entropy_bits"]), 1.5)
        self.assertAlmostEqual(
            cast(float, report["effective_labels"]), 2.8284271247461903
        )
        self.assertAlmostEqual(
            cast(float, report["normalized_entropy"]), 0.9463946303571862
        )

    def test_empty_undefined_and_single_label(self) -> None:
        empty = report_for({})
        self.assertIsNone(empty["entropy_bits"])
        self.assertIsNone(empty["effective_labels"])
        self.assertIsNone(empty["normalized_entropy"])
        single = report_for({"positive": 4})
        self.assertEqual(single["entropy_bits"], 0.0)
        self.assertEqual(single["effective_labels"], 1.0)
        self.assertIsNone(single["normalized_entropy"])

    def test_target_only_label_not_in_k(self) -> None:
        quality = cast(
            QualityReportRow,
            {
                "per_label_final": {"positive": 1, "negative": 1},
                "final_box_counts_by_label": None,
            },
        )
        from decimal import Decimal

        report = balance_report(
            quality,
            {
                "positive": Decimal(40),
                "negative": Decimal(40),
                "neutral": Decimal(20),
            },
        )
        self.assertEqual(report["labels_present"], 2)
        self.assertEqual(report["normalized_entropy"], 1.0)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["entropy_bits"], "1.0000")
        self.assertEqual(rows[0]["effective_labels"], "2.0000")
        self.assertEqual(rows[0]["normalized_entropy"], "1.0000")
        self.assertEqual(rows[0]["labels_present"], "2")


class BalanceEntropyScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "entropy-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "balance.json",
            balance_file(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.day.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_csv_agree_with_hand(self) -> None:
        targets = "positive=40\nnegative=40\nneutral=20"
        query = urllib.parse.urlencode({"targets": targets})
        for path in (
            f"/batch/{self.batch_id}/balance",
            f"/batch/{self.batch_id}/balance?{query}",
            f"/batch/{self.batch_id}/balance/print?{query}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            for text in ("1.4855", "2.8001", "0.9372", "Shannon"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["entropy_bits"], "1.4855")
        self.assertEqual(rows[0]["effective_labels"], "2.8001")
        self.assertEqual(rows[0]["normalized_entropy"], "0.9372")
        self.assertEqual(rows[0]["labels_present"], "3")


if __name__ == "__main__":
    unittest.main()
