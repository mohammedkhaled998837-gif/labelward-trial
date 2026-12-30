"""Cause share within its week on the error trend (sheet 4563).

Hand-calculated first: week of 2027-02-01 sarcasm missed 3,
neutral overuse 1, total 4, so the week shares are 75.00 and
25.00 percent. Week of 2027-02-08 sarcasm 1, neutral 3, total 4,
so 25.00 and 75.00. The overall Pareto shares stay 50.00 each:
the week share is what shows the composition flipping. A cause
absent in a listed week is a real 0.00, and an error with no
adjudication date never enters a week denominator.
"""

import csv
import datetime
import io
import unittest
from decimal import Decimal

from labelward.error_trend import trend_csv, trend_report

WEEK1 = datetime.date(2027, 2, 1)
WEEK2 = datetime.date(2027, 2, 8)


def errors() -> list[tuple[datetime.date | None, str | None]]:
    return (
        [(WEEK1, "sarcasm missed")] * 3
        + [(WEEK1, "neutral overuse")]
        + [(WEEK2, "sarcasm missed")]
        + [(WEEK2, "neutral overuse")] * 3
        + [(None, "sarcasm missed")]
    )


class ErrorTrendWeekShareTest(unittest.TestCase):
    def test_hand_example_week_shares(self) -> None:
        report = trend_report(errors())
        self.assertEqual(report["not_dated"], 1)
        self.assertEqual(
            [
                (
                    week["week"],
                    [
                        (row["cause"], row["count"], row["week_share_percent"])
                        for row in week["causes"]
                    ],
                )
                for week in report["weeks"]
            ],
            [
                (
                    "2027-W05",
                    [
                        ("neutral overuse", 1, Decimal("25.00")),
                        ("sarcasm missed", 3, Decimal("75.00")),
                    ],
                ),
                (
                    "2027-W06",
                    [
                        ("neutral overuse", 3, Decimal("75.00")),
                        ("sarcasm missed", 1, Decimal("25.00")),
                    ],
                ),
            ],
        )
        self.assertEqual(
            [row["share_percent"] for row in report["pareto"]],
            [Decimal("50.00"), Decimal("50.00")],
        )

    def test_absent_cause_and_csv_column(self) -> None:
        report = trend_report([(WEEK1, "rushed"), (WEEK1, "rushed")])
        self.assertEqual(
            report["weeks"][0]["causes"][0]["week_share_percent"],
            Decimal("100.00"),
        )
        rows = list(csv.reader(io.StringIO(trend_csv(trend_report(errors())))))
        self.assertIn("cause_week_share_percent", rows[0])
        column = rows[0].index("cause_week_share_percent")
        self.assertEqual(
            sorted(row[column] for row in rows[1:]),
            ["25.00", "25.00", "75.00", "75.00"],
        )
