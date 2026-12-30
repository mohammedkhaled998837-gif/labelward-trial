"""Bias-corrected Chao1 richness estimate (sheet 4367).

Worked example first: counts 2/1/1 give S=3 labels present,
f1=2 singletons and f2=1 doubleton, so the bias-corrected
Chao1 estimate S + f1(f1-1)/(2(f2+1)) = 3 + 2/4 = 3.5000.
The screen fixture 5/3/2 has no singletons, so the estimate
is the observed 3.0000. No finals: undefined, never 0. One
label over 4 finals: S=1, f1=0, estimate 1.0000. Two
singletons and no doubleton: 2 + 2/2 = 3.0000, defined
where the classic form divides by zero.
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


class BalanceChao1UnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertAlmostEqual(cast(float, report["chao1_richness"]), 3.5)

    def test_empty_undefined_and_edges(self) -> None:
        self.assertIsNone(report_for({})["chao1_richness"])
        self.assertEqual(report_for({"positive": 4})["chao1_richness"], 1.0)
        self.assertEqual(
            report_for({"positive": 1, "negative": 1})["chao1_richness"], 3.0
        )

    def test_target_only_label_not_counted_and_csv(self) -> None:
        quality = cast(
            QualityReportRow,
            {
                "per_label_final": {"positive": 2, "negative": 1, "neutral": 1},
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
        # rare is target-only: S=3, f1=2, f2=1, estimate 3.5000.
        self.assertAlmostEqual(cast(float, report["chao1_richness"]), 3.5)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["chao1_richness"], "3.5000")


class BalanceChao1ScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "chao1-batch",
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
            for text in ("3.0000", "Chao1"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["chao1_richness"], "3.0000")


if __name__ == "__main__":
    unittest.main()
