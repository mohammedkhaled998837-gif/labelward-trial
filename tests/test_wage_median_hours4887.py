"""Median active pay-statement hours per currency.

Hand-calculated first: active EGP statements carry 15.5 hours
(10 h + 5.5 h), 2 hours and 9 hours, so ordered 2 / 9 / 15.5
and the median statement hours is 9 beside the active total
26.5 hours. A fourth active EGP statement of 1 hour makes the
ordered hours 1 / 2 / 9 / 15.5, so the median is the mean of
the two middle values, (2 + 9) / 2 = 5.5. A cancelled USD
statement of 100 hours stays named but outside every median,
and USD has no active statement, so its median is undefined,
never 0. Median definition: NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WageMedianHoursTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        sara, _ = store.add_labeler("Sara4887")
        omar, _ = store.add_labeler("Omar4887")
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
        store.add_wage_entry(third, sara["id"], "9", "100", recorded_by="QA lead")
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

    def test_median_statement_hours_screen_print_csv(self) -> None:
        day = self.day
        status, page = day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("Median statement hours", page)
        self.assertIn("<td>9</td>", page)
        self.assertIn("26.5", page)
        status, sheet = day.get("/wages/print")
        self.assertEqual(status, 200)
        self.assertIn("Median statement hours", sheet)
        self.assertIn("<td>9</td>", sheet)
        rows = self._csv_rows()
        # 4 statements plus the EGP active Total line.
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[-1]["statement"], "Total")
        self.assertEqual(
            {
                row["currency"]: row["median_statement_hours"]
                for row in rows
                if row["standing"] == "active"
            },
            {"EGP": "9"},
        )
        cancelled = [row for row in rows if row["currency"] == "USD"]
        self.assertEqual(cancelled[0]["median_statement_hours"], "")

    def test_even_count_median_is_mean_of_two_middle(self) -> None:
        store = self.day.store
        sara = store.list_labelers()[0]
        fourth = store.create_wage_statement(
            "2027-01-25", "2027-01-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(fourth, sara["id"], "1", "100", recorded_by="QA lead")
        status, page = self.day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("<td>5.5</td>", page)
        rows = self._csv_rows()
        self.assertEqual(rows[0]["median_statement_hours"], "5.5")
        usd = [row for row in rows if row["currency"] == "USD"]
        self.assertEqual(usd[0]["median_statement_hours"], "")


if __name__ == "__main__":
    unittest.main()
