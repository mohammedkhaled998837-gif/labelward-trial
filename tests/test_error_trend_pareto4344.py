"""Pareto ranking of error causes (sheet 4344).

Hand-calculated first: dated errors sarcasm missed 5, neutral
overuse 3, uncategorised 2; total 10. Ranked largest first the
shares are 50.00 / 30.00 / 20.00 percent and the cumulative
percents 50.00 / 80.00 / 100.00. Two errors with no adjudication
date stay beside the weeks and never enter the denominator, so
the shares above are unchanged. Ties rank by cause name: rushed 1
and uncategorised 1 of 2 give 50.00 each, cumulative 50.00 then
100.00, rushed first. No dated errors: the ranking is empty, no
invented 0 percent.
"""

import csv
import datetime
import io
import unittest
from decimal import Decimal

from labelward.error_trend import trend_csv, trend_report

MONDAY = datetime.date(2027, 2, 1)


def errors() -> list[tuple[datetime.date | None, str | None]]:
    dated: list[tuple[datetime.date | None, str | None]] = (
        [(MONDAY, "sarcasm missed")] * 5
        + [(MONDAY, "neutral overuse")] * 3
        + [(MONDAY, None)] * 2
    )
    return dated + [(None, "sarcasm missed")] * 2


class ErrorTrendParetoTest(unittest.TestCase):
    def test_hand_example_ranking(self) -> None:
        report = trend_report(errors())
        self.assertEqual(report["total_errors"], 10)
        self.assertEqual(report["not_dated"], 2)
        self.assertEqual(
            [
                (
                    row["cause"],
                    row["count"],
                    row["share_percent"],
                    row["cumulative_percent"],
                )
                for row in report["pareto"]
            ],
            [
                ("sarcasm missed", 5, Decimal("50.00"), Decimal("50.00")),
                ("neutral overuse", 3, Decimal("30.00"), Decimal("80.00")),
                ("uncategorised", 2, Decimal("20.00"), Decimal("100.00")),
            ],
        )

    def test_ties_by_name_and_empty_ranking(self) -> None:
        report = trend_report([(MONDAY, None), (MONDAY, "rushed")])
        self.assertEqual(
            [row["cause"] for row in report["pareto"]],
            ["rushed", "uncategorised"],
        )
        self.assertEqual(
            [row["cumulative_percent"] for row in report["pareto"]],
            [Decimal("50.00"), Decimal("100.00")],
        )
        self.assertEqual(trend_report([])["pareto"], [])
        self.assertEqual(trend_report([(None, "rushed")])["pareto"], [])

    def test_csv_carries_ranking_values(self) -> None:
        rows = list(csv.reader(io.StringIO(trend_csv(trend_report(errors())))))
        self.assertEqual(
            rows[0],
            [
                "week",
                "week_start",
                "cause",
                "count",
                "week_total",
                "cause_total",
                "cause_share_percent",
                "cause_cumulative_percent",
                "cause_week_share_percent",
                "cause_concentration_hhi",
                "median_weekly_errors",
            ],
        )
        self.assertIn(
            [
                "2027-W05",
                "2027-02-01",
                "sarcasm missed",
                "5",
                "10",
                "5",
                "50.00",
                "50.00",
                "50.00",
                "0.3800",
                "10.00",
            ],
            rows,
        )
        self.assertIn(
            [
                "2027-W05",
                "2027-02-01",
                "uncategorised",
                "2",
                "10",
                "2",
                "20.00",
                "100.00",
                "20.00",
                "0.3800",
                "10.00",
            ],
            rows,
        )


if __name__ == "__main__":
    unittest.main()
