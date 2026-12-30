"""Median final label share beside the spread measures (sheet 4793).

Worked example first: counts 6/3/1 of 10 give final shares
60.0000/30.0000/10.0000 percent, so the median final label
share is the middle share, 30.0000 percent. Counts 6/3/2/1
of 12 give shares 50, 25, 16.6667, 8.3333, so the median is
(25 + 16.6667) / 2 = 20.8333 percent. The screen fixture
5/3/2 of 10 gives shares 50/30/20 and a median of 30.0000.
One label present is a real 100.0000, a target-only label
stays out of the median, and no finals is undefined, never 0.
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


class BalanceMedianShareUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 6, "negative": 3, "neutral": 1})
        self.assertAlmostEqual(
            cast(float, report["median_final_share_percent"]), 30.0000, places=4
        )

    def test_even_count_one_label_and_empty(self) -> None:
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"a": 6, "b": 3, "c": 2, "d": 1})[
                    "median_final_share_percent"
                ],
            ),
            20.8333,
            places=4,
        )
        self.assertAlmostEqual(
            cast(float, report_for({"positive": 4})["median_final_share_percent"]),
            100.0000,
            places=4,
        )
        self.assertIsNone(report_for({})["median_final_share_percent"])

    def test_target_only_label_not_counted_and_csv(self) -> None:
        quality = cast(
            QualityReportRow,
            {
                "per_label_final": {"positive": 6, "negative": 3, "neutral": 1},
                "final_box_counts_by_label": None,
            },
        )
        report = balance_report(
            quality,
            {
                "positive": Decimal(40),
                "negative": Decimal(30),
                "neutral": Decimal(20),
                "rare": Decimal(10),
            },
        )
        # rare is target-only: shares stay 60/30/10, median 30.
        self.assertAlmostEqual(
            cast(float, report["median_final_share_percent"]), 30.0000, places=4
        )
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["median_final_share_percent"], "30.0000")


class BalanceMedianShareScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "median-share-batch",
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

    def test_screen_print_csv_agree_with_worked_example(self) -> None:
        targets = "positive=40\nnegative=40\nneutral=20"
        query = urllib.parse.urlencode({"targets": targets})
        for path in (
            f"/batch/{self.batch_id}/balance",
            f"/batch/{self.batch_id}/balance?{query}",
            f"/batch/{self.batch_id}/balance/print?{query}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            for text in ("Median final label share 30.0000%",):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["median_final_share_percent"], "30.0000")


if __name__ == "__main__":
    unittest.main()
