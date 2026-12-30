"""Fisher's alpha diversity beside Chao1 (sheet 4381).

Worked example first: counts 2/1/1 give S=3 labels present and
N=4 finals. Fisher's alpha solves S = alpha ln(1 + N/alpha):
alpha=5 gives 5 ln(1.8) = 2.9389, below 3; alpha=5.5 gives
5.5 ln(1.7273) = 3.0060, above 3; the root is 5.4526.
The screen fixture 5/3/2 has S=3, N=10: alpha=1.45 gives
1.45 ln(7.8966) = 2.9963 and alpha=1.5 gives 3.0553, so the
root is 1.4531. No finals: undefined, never 0. Every final its
own label (S = N) has no finite alpha, so undefined, never an
invented large number. One label over 4 finals: S=1, N=4,
alpha = 0.4280.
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


class BalanceFisherUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertAlmostEqual(cast(float, report["fisher_alpha"]), 5.4526, places=4)

    def test_empty_and_all_singletons_undefined(self) -> None:
        self.assertIsNone(report_for({})["fisher_alpha"])
        self.assertIsNone(
            report_for({"positive": 1, "negative": 1, "neutral": 1})["fisher_alpha"]
        )
        self.assertAlmostEqual(
            cast(float, report_for({"positive": 4})["fisher_alpha"]),
            0.4280,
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
        # rare is target-only: S=3, N=4, alpha 5.4526 as above.
        self.assertAlmostEqual(cast(float, report["fisher_alpha"]), 5.4526, places=4)
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["fisher_alpha"], "5.4526")


class BalanceFisherScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "fisher-batch",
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
            for text in ("1.4531", "Fisher"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["fisher_alpha"], "1.4531")


if __name__ == "__main__":
    unittest.main()
