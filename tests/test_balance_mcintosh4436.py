"""McIntosh evenness beside Berger-Parker dominance (sheet 4436).

Worked example first: counts 6/3/1 give N = 10, S = 3 and
U = sqrt(36 + 9 + 1) = sqrt(46) = 6.7823, so evenness is
(10 - 6.7823) / (10 - 10/sqrt(3)) = 3.2177 / 4.2265 = 0.7613.
The screen fixture 5/3/2 gives U = sqrt(38) = 6.1644 and
(10 - 6.1644) / 4.2265 = 0.9075. Equal counts 2/2/2 give a
real 1.0000, one label is undefined (the denominator is 0),
and no finals is undefined, never 0.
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


class BalanceMcIntoshUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        report = report_for({"positive": 6, "negative": 3, "neutral": 1})
        self.assertAlmostEqual(
            cast(float, report["mcintosh_evenness"]), 0.7613, places=4
        )

    def test_equal_one_label_and_empty(self) -> None:
        self.assertAlmostEqual(
            cast(
                float,
                report_for({"positive": 2, "negative": 2, "neutral": 2})[
                    "mcintosh_evenness"
                ],
            ),
            1.0000,
            places=4,
        )
        self.assertIsNone(report_for({"positive": 4})["mcintosh_evenness"])
        self.assertIsNone(report_for({})["mcintosh_evenness"])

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
        # rare is target-only: S stays 3, so 0.7613 as above.
        self.assertAlmostEqual(
            cast(float, report["mcintosh_evenness"]), 0.7613, places=4
        )
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["mcintosh_evenness"], "0.7613")


class BalanceMcIntoshScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "mcintosh-batch",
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
            for text in ("0.9075", "McIntosh"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["mcintosh_evenness"], "0.9075")


if __name__ == "__main__":
    unittest.main()
