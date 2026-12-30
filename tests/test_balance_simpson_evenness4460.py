"""Simpson evenness beside McIntosh evenness (sheet 4460).

Worked example first: counts 6/3/1 give shares 0.6/0.3/0.1,
sum p^2 = 0.36 + 0.09 + 0.01 = 0.46, inverse Simpson
1 / 0.46 = 2.1739, and Simpson evenness is that over the
S = 3 labels present: 2.1739 / 3 = 0.7246. The screen
fixture 5/3/2 gives sum p^2 = 0.38, inverse 2.6316, and
2.6316 / 3 = 0.8772. Equal counts 2/2/2 give a real
1.0000, one label gives a real 1.0000 (inverse 1 over
S = 1), and no finals is undefined, never 0.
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


class BalanceSimpsonEvennessUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 6, "negative": 3, "neutral": 1})
        self.assertAlmostEqual(
            cast(float, report["simpson_evenness"]), 0.7246, places=4
        )

    def test_equal_one_label_and_empty(self) -> None:
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"positive": 2, "negative": 2, "neutral": 2})[
                    "simpson_evenness"
                ],
            ),
            1.0000,
            places=4,
        )
        self.assertAlmostEqual(
            cast(float, report_for({"positive": 4})["simpson_evenness"]),
            1.0000,
            places=4,
        )
        self.assertIsNone(report_for({})["simpson_evenness"])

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
        # rare is target-only: S stays 3, so 0.7246 as above.
        self.assertAlmostEqual(
            cast(float, report["simpson_evenness"]), 0.7246, places=4
        )
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["simpson_evenness"], "0.7246")


class BalanceSimpsonEvennessScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "simpson-evenness-batch",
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
            for text in ("0.8772", "Simpson evenness"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["simpson_evenness"], "0.8772")


if __name__ == "__main__":
    unittest.main()
