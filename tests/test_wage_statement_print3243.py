"""Printable wage statement, hand-calculated first.

Period 2026-12-21..2026-12-27, currency EGP and 2 decimal places
declared by the leader: Sara 37.5 h x 120.00 = 4500.00; Omar
32.25 h x 95.50 = 3079.875 -> 3079.88 half-up; Mona 10 h x 50 =
500.00 then cancelled. Print shows Sara and Omar as the payable
lines, totals 69.75 hours and 7579.88 (sum of the rounded lines),
and names Mona as the 1 cancelled entry excluded, with her
reason, so she is not dropped silently. Correcting Omar to 30 h prints
2865.00 and total 7365.00 with the old 3079.88 gone.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay


class WageStatementPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.mona, _ = self.store.add_labeler("Mona")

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
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
        )
        return int(self.store.list_wage_statements()[0]["id"])

    def add(self, statement_id: int, labeler_id: int, hours: str, rate: str) -> None:
        self.post(
            f"/wages/{statement_id}/entries",
            {
                "labeler_id": str(labeler_id),
                "hours": hours,
                "hourly_rate": rate,
                "recorded_by": "QA lead",
            },
        )

    def test_print_page_matches_screen_and_csv(self) -> None:
        statement_id = self.make_statement()
        self.add(statement_id, self.sara["id"], "37.5", "120.00")
        self.add(statement_id, self.omar["id"], "32.25", "95.50")
        self.add(statement_id, self.mona["id"], "10", "50")
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        entries = {e["labeler_name"]: e for e in statement["entries"]}
        self.post(
            f"/wages/{statement_id}/entries/{entries['Mona']['id']}/cancel",
            {"reason": "Paid in the previous statement.", "actor": "QA lead"},
        )

        # The statement screen links to the print page.
        status, screen = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn(f'href="/wages/{statement_id}/print"', screen)

        status, page = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        for text in (
            "2026-12-21",
            "2026-12-27",
            "EGP",
            "Sara",
            "37.5",
            "4500.00",
            "Omar",
            "32.25",
            "95.50",
            "3079.88",
            "69.75",
            "7579.88",
            "QA lead",
            "1 cancelled entry",
            "@media print",
        ):
            self.assertIn(text, page)
        # The cancelled line is not a payable row on paper, but
        # Mona is named as excluded with her reason, not dropped.
        self.assertNotIn("<td>Mona</td>", page)
        self.assertIn("Mona (Paid in the previous statement.", page)
        self.assertNotIn(">500.00<", page)
        # A printed statement carries no editing controls or nav.
        for control in ("<form", "<input", "<button", "<nav", "<select"):
            self.assertNotIn(control, page)
        # Screen-only links back and to the CSV export.
        self.assertIn(f'href="/wages/{statement_id}.csv"', page)
        self.assertIn("no-print", page)

        # The CSV export agrees with the printed totals.
        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        # Active rates 120.00 and 95.50: median 107.75 by hand.
        self.assertIn("Median hourly rate: 107.75", page)
        self.assertIn(
            [
                "Labeler",
                "Hours",
                "Hourly rate",
                "Currency",
                "Pay",
                "median_hourly_rate",
            ],
            rows,
        )
        self.assertIn(["Total", "69.75", "", "EGP", "7579.88", "107.75"], rows)
        self.assertIn(["Cancelled entries excluded", "1"], rows)
        self.assertIn(
            ["Cancelled entry excluded", "Mona", "Paid in the previous statement."],
            rows,
        )

        # Correct Omar; the print page shows the new line only.
        self.post(
            f"/wages/{statement_id}/entries/{entries['Omar']['id']}/correct",
            {
                "hours": "30",
                "hourly_rate": "95.50",
                "reason": "Timesheet said 30, not 32.25.",
                "actor": "QA lead",
            },
        )
        status, page = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("2865.00", page)
        self.assertIn("7365.00", page)
        self.assertNotIn("3079.88", page)

    def test_empty_cancelled_and_unknown_statement(self) -> None:
        statement_id = self.make_statement()
        status, page = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("No entries", page)
        self.assertIn("0.00", page)

        self.add(statement_id, self.sara["id"], "10", "50")
        self.post(
            f"/wages/{statement_id}/cancel",
            {"reason": "Wrong period declared.", "actor": "QA lead"},
        )
        status, page = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 400)
        self.assertIn("cancelled", page)
        self.assertIn("Wrong period declared.", page)
        self.assertNotIn("500.00", page)

        self.post(
            f"/wages/{statement_id}/restore",
            {"reason": "Period was right after all.", "actor": "QA lead"},
        )
        status, page = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("500.00", page)

        status, _ = self.day.get("/wages/999999/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
