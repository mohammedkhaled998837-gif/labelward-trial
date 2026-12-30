"""Margalef richness of the final label distribution (sheet 4335).

Hand-calculated first: counts 2/1/1 give S=3 labels present and
N=4 finals, so (S-1)/ln(N) = 2/ln(4) = 2/1.386294 = 1.4427.
The screen fixture 5/3/2 gives S=3, N=10, 2/ln(10) = 0.8686.
No finals: undefined, never 0. One final: ln(1) = 0, undefined.
One label over 4 finals: (1-1)/ln(4) = 0.0000 is a true value.
"""

import csv
import io
import math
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


class BalanceMargalefUnitTest(unittest.TestCase):
    def test_hand_example(self) -> None:
        report = report_for({"positive": 2, "negative": 1, "neutral": 1})
        self.assertAlmostEqual(
            cast(float, report["margalef_richness"]), 2 / math.log(4)
        )

    def test_empty_and_single_final_undefined_single_label_zero(self) -> None:
        self.assertIsNone(report_for({})["margalef_richness"])
        self.assertIsNone(report_for({"positive": 1})["margalef_richness"])
        self.assertEqual(report_for({"positive": 4})["margalef_richness"], 0.0)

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
        # S=2 present (neutral target-only excluded), N=2: 1/ln(2).
        self.assertAlmostEqual(
            cast(float, report["margalef_richness"]), 1 / math.log(2)
        )
        rows = list(csv.DictReader(io.StringIO(balance_csv(report))))
        self.assertEqual(rows[0]["margalef_richness"], "1.4427")


class BalanceMargalefScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "margalef-batch",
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
            for text in ("0.8686", "Margalef"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["margalef_richness"], "0.8686")


if __name__ == "__main__":
    unittest.main()
