"""Standing share of issued report versions.

Worked example first: no versions means the share is undefined
and the CSV is the header only. Issue months 2026-09, 2026-10,
2026-11 and 2026-12 (4 versions) and withdraw 2026-09: standing
3 of 4 = 75.00% on the Periods screen, the printable register
and every CSV row. Withdraw 2026-10 as well: 2 of 4 = 50.00%.
Unit edges: 1 of 3 = 33.33%, 1 of 160 = 0.63% (half-up), and
every version withdrawn is a true 0.00%, never undefined.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.pages.issued_reports_print import standing_share_percent
from labelward.store_periods_issue_types import IssuedPeriodRow
from tests.http_helper import HttpDay


def rows(*statuses: str) -> list[IssuedPeriodRow]:
    return [{"status": status} for status in statuses]


class IssuedStandingShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_share_edges(self) -> None:
        self.assertIsNone(standing_share_percent(rows()))
        self.assertEqual(
            standing_share_percent(rows("issued", "withdrawn", "withdrawn")),
            Decimal("33.33"),
        )
        self.assertEqual(
            standing_share_percent(rows("issued", *(["withdrawn"] * 159))),
            Decimal("0.63"),
        )
        self.assertEqual(
            standing_share_percent(rows("withdrawn", "withdrawn")),
            Decimal("0.00"),
        )
        self.assertEqual(
            standing_share_percent(rows("issued", "issued")),
            Decimal("100.00"),
        )

    def test_standing_share_screen_print_csv(self) -> None:
        day = self.day
        store = self.store
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("standing share undefined", page)
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("standing share undefined", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        parsed = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(parsed), 1)
        self.assertIn("standing_share_percent", parsed[0])

        store.set_fiscal_start_month(1, actor="QA lead")
        issued = {}
        for month in ("2026-09", "2026-10", "2026-11", "2026-12"):
            version = store.issue_period(
                "month",
                month,
                issuer="Lead",
                issued_date="2027-01-05",
                note="close",
            )
            assert version is not None
            issued[month] = version["id"]
        store.withdraw_issued_period(issued["2026-09"], "wrong", "Mona")

        # 3 standing of 4 versions = 75.00% everywhere.
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("standing share 75.00%", page)
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Issued reports 4", sheet)
        self.assertIn("issued 3", sheet)
        self.assertIn("withdrawn 1", sheet)
        self.assertIn("standing share 75.00%", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        parsed = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(parsed), 1 + 4)
        column = parsed[0].index("standing_share_percent")
        self.assertEqual([row[column] for row in parsed[1:]], ["75.00"] * 4)

        store.withdraw_issued_period(issued["2026-10"], "wrong", "Mona")
        # 2 standing of 4 versions = 50.00% everywhere.
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("standing share 50.00%", page)
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("standing share 50.00%", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        parsed = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[column] for row in parsed[1:]], ["50.00"] * 4)


if __name__ == "__main__":
    unittest.main()
