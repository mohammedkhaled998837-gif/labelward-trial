"""Wages-list CSV carries the active total line screen/print show.

Hand-calculated first (sheet 5702 note 1): statement 1 in EGP,
2 decimal places: Amina 6.25 h x 33.33 = 208.3125 -> 208.31,
Bilal 4.5 h x 33.33 = 149.985 -> 149.99, Carol 2.5 h x 10.01
= 25.025 -> 25.03; total 208.31 + 149.99 + 25.03 = 383.33,
hours 6.25 + 4.5 + 2.5 = 13.25. Statement 2 in EGP: Amina
2 h x 10 = 20.00. Statement 3 in EGP: Bilal 5 h x 100 = 500.00,
then cancelled, so excluded. Active EGP total is therefore
383.33 + 20.00 = 403.33 over 13.25 + 2 = 15.25 hours and
2 active statements; the cancelled 500.00 is not in it.
A fourth active statement in USD, Carol 1 h x 7 = 7.00, gets
its own USD total line: no cross-currency sum is invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from tests.http_helper import HttpDay


class WageListTotalCsvTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        amina, _ = store.add_labeler("Amina")
        bilal, _ = store.add_labeler("Bilal")
        carol, _ = store.add_labeler("Carol")
        first = store.create_wage_statement(
            "2026-12-01", "2026-12-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(first, amina["id"], "6.25", "33.33", recorded_by="QA")
        store.add_wage_entry(first, bilal["id"], "4.5", "33.33", recorded_by="QA")
        store.add_wage_entry(first, carol["id"], "2.5", "10.01", recorded_by="QA")
        second = store.create_wage_statement(
            "2027-01-01", "2027-01-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(second, amina["id"], "2", "10", recorded_by="QA")
        third = store.create_wage_statement(
            "2027-02-01", "2027-02-28", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(third, bilal["id"], "5", "100", recorded_by="QA")
        store.cancel_wage_statement(third, reason="wrong month", actor="QA lead")
        fourth = store.create_wage_statement(
            "2027-01-01", "2027-01-31", "USD", "2", created_by="QA lead"
        )
        store.add_wage_entry(fourth, carol["id"], "1", "7", recorded_by="QA")

    def tearDown(self) -> None:
        self.day.close()

    def _csv_rows(self) -> list[dict[str, str]]:
        status, raw, _ = self.day.request("GET", "/wages.csv")
        self.assertEqual(status, 200)
        return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))

    def test_csv_total_line_per_currency_excludes_cancelled(self) -> None:
        rows = self._csv_rows()
        statements = [row for row in rows if row["statement"] != "Total"]
        totals = [row for row in rows if row["statement"] == "Total"]
        self.assertEqual(len(statements), 4)
        self.assertEqual(len(totals), 2)
        by_currency = {row["currency"]: row for row in totals}
        egp = by_currency["EGP"]
        self.assertEqual(egp["total_pay"], "403.33")
        self.assertEqual(egp["total_hours"], "15.25")
        self.assertIn("active total", egp["standing"])
        self.assertIn("2", egp["standing"])
        self.assertEqual(by_currency["USD"]["total_pay"], "7.00")
        self.assertEqual(by_currency["USD"]["total_hours"], "1")
        # Printed active lines sum to the printed total, per currency.
        for currency, total in by_currency.items():
            active = [
                row
                for row in statements
                if row["currency"] == currency and row["standing"] == "active"
            ]
            self.assertEqual(
                sum(Decimal(row["total_pay"]) for row in active),
                Decimal(total["total_pay"]),
            )
            self.assertEqual(
                sum(Decimal(row["total_hours"]) for row in active),
                Decimal(total["total_hours"]),
            )
        cancelled = [row for row in statements if "cancelled" in row["standing"]]
        self.assertEqual([row["total_pay"] for row in cancelled], ["500.00"])
        # Screen and print show the same EGP total the CSV now carries.
        for path in ("/wages", "/wages/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("403.33", page)
            self.assertIn("15.25", page)

    def test_no_active_statement_no_total_line(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            solo, _ = store.add_labeler("Solo")
            only = store.create_wage_statement(
                "2027-03-01", "2027-03-31", "EGP", "2", created_by="QA lead"
            )
            store.add_wage_entry(only, solo["id"], "5", "100", recorded_by="QA")
            store.cancel_wage_statement(only, reason="wrong month", actor="QA")
            status, raw, _ = day.request("GET", "/wages.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
            self.assertEqual(len(rows), 1)
            self.assertNotEqual(rows[0]["statement"], "Total")
            self.assertIn("cancelled", rows[0]["standing"])
        finally:
            day.close()
