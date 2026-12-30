"""Berger-Parker dominance beside Fisher's alpha (sheet 4406).

Worked example first: counts 6/3/1 give a final total of 10 and a
largest count of 6, so dominance is 6/10 = 0.6000. The screen
fixture 5/3/2 gives 5/10 = 0.5000. Equal counts 2/2/2 give
2/6 = 0.3333, one label over 4 finals gives a real 1.0000, and
no finals is undefined, never 0.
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


class BalanceBergerParkerUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 6, "negative": 3, "neutral": 1})
        self.assertAlmostEqual(
            cast(float, report["berger_parker_dominance"]), 0.6000, places=4
        )

    def test_equal_one_label_and_empty(self) -> None:
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"positive": 2, "negative": 2, "neutral": 2})[
                    "berger_parker_dominance"
                ],
            ),
            0.3333,
            places=4,
        )
        self.assertAlmostEqual(
            cast(float, report_for({"positive": 4})["berger_parker_dominance"]),
            1.0000,
            places=4,
        )
        self.assertIsNone(report_for({})["berger_parker_dominance"])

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
        # rare is target-only: largest 6 of 10 finals, as above.
        self.assertAlmostEqual(
            cast(float, report["berger_parker_dominance"]), 0.6000, places=4
        )
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["berger_parker_dominance"], "0.6000")


class BalanceBergerParkerScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "berger-parker-batch",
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
            for text in ("0.5000", "Berger-Parker"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["berger_parker_dominance"], "0.5000")


if __name__ == "__main__":
    unittest.main()
