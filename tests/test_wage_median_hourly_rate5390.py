"""Median hourly rate of a wage statement's active entries.

Hand-calculated first: active rates 120.00, 95.50 and 80, with
a cancelled 50 outside, sort to 80/95.50/120.00 so the median
hourly rate is 95.50 beside the total on the statement screen,
the printable sheet and every accountant CSV entry/total row.
Adding an active 100 sorts to 80/95.50/100/120.00, even median
(95.50+100)/2 = 97.75. An empty statement is undefined on
screen and print with a blank CSV median cell, never 0. In the
unit, huge rates 123456789012345678901234567890 and
123456789012345678901234567892 have exact median
123456789012345678901234567891, with no 28-digit rounding.
"""

import csv
import io
import unittest
from collections.abc import Mapping
from decimal import Decimal

from labelward.store_wages_read import median_hourly_rate
from tests.http_helper import FieldValue, HttpDay


class MedianHourlyRateUnitTest(unittest.TestCase):
    def test_exact_median(self) -> None:
        self.assertEqual(
            median_hourly_rate([Decimal("120.00"), Decimal("95.50"), Decimal("80")]),
            Decimal("95.50"),
        )
        self.assertEqual(
            median_hourly_rate(
                [
                    Decimal("123456789012345678901234567890"),
                    Decimal("123456789012345678901234567892"),
                ]
            ),
            Decimal("123456789012345678901234567891"),
        )
        self.assertIsNone(median_hourly_rate([]))


class WageMedianHourlyRateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.labelers = {}
        for name in ("Sara5390", "Omar5390", "Mona5390", "Layla5390", "Karl5390"):
            labeler, _ = self.store.add_labeler(name)
            self.labelers[name] = labeler["id"]

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer="/wages")
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def make_statement(self) -> int:
        self.post(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP5390",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
        )
        return int(self.store.list_wage_statements()[0]["id"])

    def add(self, statement_id: int, name: str, rate: str) -> None:
        self.post(
            f"/wages/{statement_id}/entries",
            {
                "labeler_id": str(self.labelers[name]),
                "hours": "10",
                "hourly_rate": rate,
                "recorded_by": "QA lead",
            },
        )

    def check(self, statement_id: int, median: str) -> None:
        status, screen = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"Median hourly rate: {median}", screen)
        status, sheet = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn(f"Median hourly rate: {median}", sheet)
        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        header = next(row for row in rows if row and row[0] == "Labeler")
        self.assertEqual(header[-1], "median_hourly_rate")
        entry_rows = [
            row for row in rows if len(row) == len(header) and row[0] != "Labeler"
        ]
        self.assertTrue(entry_rows)
        self.assertEqual({row[-1] for row in entry_rows}, {median})

    def test_median_beside_total_screen_print_csv(self) -> None:
        statement_id = self.make_statement()
        self.add(statement_id, "Sara5390", "120.00")
        self.add(statement_id, "Omar5390", "95.50")
        self.add(statement_id, "Layla5390", "80")
        self.add(statement_id, "Mona5390", "50")
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        entries = {e["labeler_name"]: e for e in statement["entries"]}
        self.post(
            f"/wages/{statement_id}/entries/{entries['Mona5390']['id']}/cancel",
            {"reason": "Paid earlier.", "actor": "QA lead"},
        )
        self.check(statement_id, "95.50")

        self.add(statement_id, "Karl5390", "100")
        self.check(statement_id, "97.75")

    def test_empty_statement_undefined(self) -> None:
        statement_id = self.make_statement()
        status, screen = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median hourly rate: undefined", screen)
        status, sheet = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Median hourly rate: undefined", sheet)
        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        header = next(row for row in rows if row and row[0] == "Labeler")
        self.assertEqual(header[-1], "median_hourly_rate")
        total = next(row for row in rows if row and row[0] == "Total")
        self.assertEqual(len(total), len(header))
        self.assertEqual(total[-1], "")


if __name__ == "__main__":
    unittest.main()
