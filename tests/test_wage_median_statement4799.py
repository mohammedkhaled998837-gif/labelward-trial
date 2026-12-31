"""Median active pay-statement total per currency.

Hand-calculated first: active EGP statements pay 1440.00
(10 h x 100 + 5.5 h x 80), 200.00 (2 h x 100) and 500.00
(5 h x 100), so ordered 200.00 / 500.00 / 1440.00 and the
median statement pay is 500.00 beside the active total
2140.00. A fourth active EGP statement of 100.00 makes the
ordered pays 100.00 / 200.00 / 500.00 / 1440.00, so the
median is the mean of the two middle values,
(200.00 + 500.00) / 2 = 350.00. A cancelled USD statement
of 10000 stays named but outside every median, and USD has
no active statement, so its median is undefined, never 0.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WageMedianStatementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        sara, _ = store.add_labeler("Sara4799")
        omar, _ = store.add_labeler("Omar4799")
        first = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(first, sara["id"], "10", "100", recorded_by="QA lead")
        store.add_wage_entry(first, omar["id"], "5.5", "80", recorded_by="QA lead")
        second = store.create_wage_statement(
            "2027-01-11", "2027-01-17", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(second, sara["id"], "2", "100", recorded_by="QA lead")
        third = store.create_wage_statement(
            "2027-01-18", "2027-01-24", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(third, sara["id"], "5", "100", recorded_by="QA lead")
        cancelled = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "USD", "0", created_by="QA lead"
        )
        store.add_wage_entry(
            cancelled,
            sara["id"],
            "100",
            "100",
            recorded_by="QA lead",
            confirm_duplicate_period=True,
            duplicate_period_reason="second statement for the same period in USD",
        )
        store.cancel_wage_statement(
            cancelled, reason="duplicate period", actor="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def _csv_rows(self) -> list[dict[str, str]]:
        status, raw, _ = self.day.request("GET", "/wages.csv")
        self.assertEqual(status, 200)
        return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))

    def test_median_statement_pay_screen_print_csv(self) -> None:
        day = self.day
        status, page = day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("Median statement pay", page)
        self.assertIn("500.00", page)
        self.assertIn("2140.00", page)
        status, sheet = day.get("/wages/print")
        self.assertEqual(status, 200)
        self.assertIn("Median statement pay", sheet)
        self.assertIn("500.00", sheet)
        rows = self._csv_rows()
        # 4 statements plus the EGP active Total line.
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[-1]["statement"], "Total")
        self.assertEqual(
            {
                row["currency"]: row["median_statement_pay"]
                for row in rows
                if row["standing"] == "active"
            },
            {"EGP": "500.00"},
        )
        cancelled = [row for row in rows if row["currency"] == "USD"]
        self.assertEqual(cancelled[0]["median_statement_pay"], "")

    def test_even_count_median_is_mean_of_two_middle(self) -> None:
        store = self.day.store
        sara = store.list_labelers()[0]
        fourth = store.create_wage_statement(
            "2027-01-25", "2027-01-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(fourth, sara["id"], "1", "100", recorded_by="QA lead")
        status, page = self.day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("350.00", page)
        rows = self._csv_rows()
        self.assertEqual(rows[0]["median_statement_pay"], "350.00")
        usd = [row for row in rows if row["currency"] == "USD"]
        self.assertEqual(usd[0]["median_statement_pay"], "")


if __name__ == "__main__":
    unittest.main()
