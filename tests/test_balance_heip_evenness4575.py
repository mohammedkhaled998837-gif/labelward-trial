"""Heip evenness beside Simpson evenness (sheet 4575).

Worked example first: counts 6/3/1 give Shannon entropy
H = 1.2955 bits, effective labels 2^H = 2.4546, and Heip
evenness (2.4546 - 1) / (3 - 1) = 0.7273 over the S = 3
labels present. The screen fixture 5/3/2 gives H = 1.4855,
effective 2.8001, and (2.8001 - 1) / 2 = 0.9000. Equal
counts 2/2/2 give a real 1.0000; one label is undefined
(the S - 1 denominator is 0), and no finals is undefined,
never 0.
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


class BalanceHeipEvennessUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 6, "negative": 3, "neutral": 1})
        self.assertAlmostEqual(cast(float, report["heip_evenness"]), 0.7273, places=4)

    def test_equal_one_label_and_empty(self) -> None:
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"positive": 2, "negative": 2, "neutral": 2})[
                    "heip_evenness"
                ],
            ),
            1.0000,
            places=4,
        )
        self.assertIsNone(report_for({"positive": 4})["heip_evenness"])
        self.assertIsNone(report_for({})["heip_evenness"])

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
        # rare is target-only: S stays 3, so 0.7273 as above.
        self.assertAlmostEqual(cast(float, report["heip_evenness"]), 0.7273, places=4)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["heip_evenness"], "0.7273")


class BalanceHeipEvennessScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "heip-evenness-batch",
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
            for text in ("0.9000", "Heip evenness"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["heip_evenness"], "0.9000")


if __name__ == "__main__":
    unittest.main()
