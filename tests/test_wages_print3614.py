"""Printable pay-statements list.

Hand-calculated first: statement 1 in =EGP, Sara 10 h x 100 =
1000.00 and Omar 5.5 h x 80 = 440.00, so 15.5 hours and 1440.00.
Statement 2 in <USD>, Nadia 4 h x 25 = 100, then cancelled as a
duplicate period, so it stays named but outside the active totals.
Statement 3 in =EGP, Sara 2 h x 100 = 200.00, 2 hours.
List: statements 3, active 2, cancelled 1; active =EGP totals
17.5 hours and 1640.00; no cross-currency sum is invented.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WagesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        nadia, _ = store.add_labeler("Nadia")
        first = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "=EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(first, sara["id"], "10", "100", recorded_by="QA lead")
        store.add_wage_entry(first, omar["id"], "5.5", "80", recorded_by="QA lead")
        second = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "<USD>", "0", created_by="QA lead"
        )
        store.add_wage_entry(second, nadia["id"], "4", "25", recorded_by="QA lead")
        store.cancel_wage_statement(
            second, reason="duplicate <period>", actor="QA lead"
        )
        third = store.create_wage_statement(
            "2027-01-11", "2027-01-17", "=EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(third, sara["id"], "2", "100", recorded_by="QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_list_same_rows_as_screen_and_csv(self) -> None:
        day = self.day
        status, page = day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("/wages/print", page)
        self.assertIn("/wages.csv", page)
        status, sheet = day.get("/wages/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable pay statements", sheet)
        self.assertIn("Statements 3", sheet)
        self.assertIn("Active 2", sheet)
        self.assertIn("Cancelled 1", sheet)
        self.assertIn("15.5", sheet)
        self.assertIn("1440.00", sheet)
        self.assertIn("200.00", sheet)
        self.assertIn("17.5", sheet)
        self.assertIn("1640.00", sheet)
        self.assertIn("=EGP", sheet)
        self.assertIn("&lt;USD&gt;", sheet)
        self.assertNotIn("<USD>", sheet)
        self.assertIn("duplicate &lt;period&gt;", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw, _ = day.request("GET", "/wages.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        # 3 statements plus the =EGP active Total line (17.5 h,
        # 1640.00 by hand above); cancelled <USD> has no total.
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[3]["statement"], "Total")
        self.assertEqual(rows[3]["currency"], "'=EGP")
        self.assertEqual(rows[3]["total_hours"], "17.5")
        self.assertEqual(rows[3]["total_pay"], "1640.00")
        self.assertEqual(rows[0]["currency"], "'=EGP")
        self.assertEqual(rows[0]["total_hours"], "15.5")
        self.assertEqual(rows[0]["total_pay"], "1440.00")
        self.assertEqual(rows[0]["standing"], "active")
        self.assertEqual(rows[1]["currency"], "<USD>")
        self.assertIn("cancelled", rows[1]["standing"])
        self.assertIn("duplicate <period>", rows[1]["standing"])
        self.assertEqual(rows[2]["total_pay"], "200.00")

    def test_empty_list_prints_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/wages/print")
            self.assertEqual(status, 200)
            self.assertIn("Statements 0", sheet)
            self.assertIn("No pay statements yet.", sheet)
            status, raw, _ = day.request("GET", "/wages.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.decode("utf-8").strip().splitlines()), 1)
        finally:
            day.close()
