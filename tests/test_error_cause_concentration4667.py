"""Error-cause concentration beside the Pareto ranking (sheet 4667).

Hand-calculated first: dated errors sarcasm missed 5, neutral
overuse 3, uncategorised 2; total 10. The cause shares are
0.5 / 0.3 / 0.2, so the Herfindahl-Hirschman concentration
(sum of squared shares) is 0.25 + 0.09 + 0.04 = 0.3800. Two
errors with no adjudication date stay beside the weeks and never
enter the denominator. One cause only gives a real 1.0000, two
equal causes give 0.5000, and no dated errors is undefined,
never an invented 0. No concentrated/not-concentrated band is
applied; none is sourced as a rule for this team.
"""

import csv
import datetime
import io
import unittest
from decimal import Decimal

from labelward.error_trend import trend_csv, trend_report
from labelward.pages.batches_quality_summary import pareto_table

MONDAY = datetime.date(2027, 2, 1)


def errors() -> list[tuple[datetime.date | None, str | None]]:
    dated: list[tuple[datetime.date | None, str | None]] = (
        [(MONDAY, "sarcasm missed")] * 5
        + [(MONDAY, "neutral overuse")] * 3
        + [(MONDAY, None)] * 2
    )
    return dated + [(None, "sarcasm missed")] * 2


class ErrorCauseConcentrationTest(unittest.TestCase):
    def test_hand_example_concentration(self) -> None:
        report = trend_report(errors())
        self.assertEqual(report["cause_concentration"], Decimal("0.3800"))
        self.assertIn("0.3800", pareto_table(report))

    def test_single_equal_and_empty(self) -> None:
        single = trend_report([(MONDAY, "rushed")] * 4)
        self.assertEqual(single["cause_concentration"], Decimal("1.0000"))
        equal = trend_report([(MONDAY, "rushed"), (MONDAY, None)])
        self.assertEqual(equal["cause_concentration"], Decimal("0.5000"))
        empty = trend_report([(None, "rushed")])
        self.assertIsNone(empty["cause_concentration"])
        self.assertIn("undefined", pareto_table(empty))

    def test_csv_column(self) -> None:
        rows = list(csv.reader(io.StringIO(trend_csv(trend_report(errors())))))
        self.assertIn("cause_concentration_hhi", rows[0])
        column = rows[0].index("cause_concentration_hhi")
        self.assertEqual({row[column] for row in rows[1:]}, {"0.3800"})
