"""Simpson diversity of the final label distribution (sheet 4252).

Hand-calculated first: counts 2/1/1 of 4 give shares .5/.25/.25,
sum of squared shares .25+.0625+.0625 = .375, so Gini-Simpson
1-.375 = 0.6250 and inverse Simpson 1/.375 = 2.6667. The screen
fixture 5/3/2 of 10 gives shares .5/.3/.2, squared sum
.25+.09+.04 = .38, Gini-Simpson 0.6200, inverse 2.6316. No finals:
undefined, never 0. One label present: Gini-Simpson 0.0000 and
inverse 1.0000 are true values.
"""

import csv
import io
import unittest
import urllib.parse
from decimal import Decimal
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


class BalanceSimpsonUnitTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertAlmostEqual(cast(float, report["simpson_diversity"]), 0.625)
        self.assertAlmostEqual(
            cast(float, report["inverse_simpson"]), 2.6666666666666665
        )

    def test_empty_undefined_and_single_label(self) -> None:
        empty = report_for({})
        self.assertIsNone(empty["simpson_diversity"])
        self.assertIsNone(empty["inverse_simpson"])
        single = report_for({"positive": 4})
        self.assertEqual(single["simpson_diversity"], 0.0)
        self.assertEqual(single["inverse_simpson"], 1.0)

    def test_target_only_label_not_counted_and_csv(self) -> None:
        quality = cast(
            QualityReportRow,
            {
                "per_label_final": {"positive": 1, "negative": 1},
                "final_box_counts_by_label": None,
            },
        )
        report = balance_report(
            quality,
            {
                "positive": Decimal(40),
                "negative": Decimal(40),
                "neutral": Decimal(20),
            },
        )
        # Shares .5/.5: squared sum .5, Gini-Simpson .5, inverse 2.
        self.assertEqual(report["simpson_diversity"], 0.5)
        self.assertEqual(report["inverse_simpson"], 2.0)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["simpson_diversity"], "0.5000")
        self.assertEqual(rows[0]["inverse_simpson"], "2.0000")


class BalanceSimpsonScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "simpson-batch",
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
            for text in ("0.6200", "2.6316", "Simpson"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["simpson_diversity"], "0.6200")
        self.assertEqual(rows[0]["inverse_simpson"], "2.6316")


if __name__ == "__main__":
    unittest.main()
