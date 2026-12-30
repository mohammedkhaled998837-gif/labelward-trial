"""Good's sample coverage beside Fisher's alpha (sheet 4407).

Worked example first: counts 2/1/1 give f1=2 labels with one
final and N=4 finals, so Good's coverage estimate is
1 - f1/N = 1 - 2/4 = 0.5000: the next final is as likely to
carry a label not seen yet as one already seen. The screen
fixture 5/3/2 has no singleton label, f1=0 and N=10, so
coverage is 1 - 0/10 = 1.0000. No finals: undefined, never 0.
Every final its own label (1/1/1): f1=3, N=3, coverage
1 - 3/3 = 0.0000, a real zero. One label over 4 finals:
f1=0, coverage 1.0000.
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


class BalanceGoodCoverageUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertAlmostEqual(cast(float, report["good_coverage"]), 0.5000, places=4)

    def test_empty_undefined_all_singletons_real_zero(self) -> None:
        self.assertIsNone(report_for({})["good_coverage"])
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"positive": 1, "negative": 1, "neutral": 1})[
                    "good_coverage"
                ],
            ),
            0.0000,
            places=4,
        )
        self.assertAlmostEqual(
            cast(float, report_for({"positive": 4})["good_coverage"]),
            1.0000,
            places=4,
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
        # rare is target-only: f1=2, N=4, coverage 0.5000 as above.
        self.assertAlmostEqual(cast(float, report["good_coverage"]), 0.5000, places=4)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["good_coverage"], "0.5000")


class BalanceGoodCoverageScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "coverage-batch",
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
            for text in ("1.0000", "Good"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["good_coverage"], "1.0000")


if __name__ == "__main__":
    unittest.main()
