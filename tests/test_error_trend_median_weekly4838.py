"""Median weekly dated errors beside the error-cause trend.

Hand-calculated first (sheet 4838): listed ISO weeks carry dated
error totals 2, 1, and 1, so ordered 1, 1, 2 the median weekly
dated errors is 1.00. Five errors with no adjudication date stay
beside the weeks and never enter the median. Adding a fourth
listed week with 4 dated errors gives ordered totals 1, 1, 2, 4,
so the even-count median is (1 + 2) / 2 = 1.50. Only weeks with
dated errors are listed, so an unlisted calendar week is not
counted as a zero week. No listed week means undefined, never 0,
and no weekly-error target is invented.
"""

import csv
import datetime
import io
import unittest
from decimal import Decimal

from labelward.error_trend import trend_csv, trend_report
from labelward.pages.batches_quality_summary import median_weekly_text

WEEK1 = datetime.date(2027, 2, 1)
WEEK2 = datetime.date(2027, 2, 8)
WEEK3 = datetime.date(2027, 2, 15)
WEEK4 = datetime.date(2027, 2, 22)


def errors() -> list[tuple[datetime.date | None, str | None]]:
    return (
        [(WEEK1, "rushed")] * 2
        + [(WEEK2, "rushed")]
        + [(WEEK3, None)]
        + [(None, "rushed")] * 5
    )


class ErrorTrendMedianWeeklyTest(unittest.TestCase):
    def test_hand_example_even_count_and_empty(self) -> None:
        report = trend_report(errors())
        self.assertEqual([week["total"] for week in report["weeks"]], [2, 1, 1])
        self.assertEqual(report["median_weekly_errors"], Decimal("1.00"))
        self.assertEqual(report["not_dated"], 5)

        even = trend_report(errors() + [(WEEK4, "rushed")] * 4)
        self.assertEqual([week["total"] for week in even["weeks"]], [2, 1, 1, 4])
        self.assertEqual(even["median_weekly_errors"], Decimal("1.50"))

        self.assertIsNone(trend_report([])["median_weekly_errors"])
        self.assertIsNone(trend_report([(None, "rushed")])["median_weekly_errors"])

    def test_csv_and_screen_text_carry_median(self) -> None:
        report = trend_report(errors() + [(WEEK4, "rushed")] * 4)
        rows = list(csv.reader(io.StringIO(trend_csv(report))))
        self.assertEqual(rows[0][-1], "median_weekly_errors")
        self.assertTrue(all(row[-1] == "1.50" for row in rows[1:]))

        text = median_weekly_text(report)
        self.assertIn("Median weekly dated errors 1.50", text)
        self.assertIn("listed week", text)
        self.assertIn("NIST/SEMATECH e-Handbook 1.3.5.1", text)
        self.assertIn(
            "undefined",
            median_weekly_text(trend_report([(None, "rushed")])),
        )


if __name__ == "__main__":
    unittest.main()
