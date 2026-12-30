"""Printable fiscal-year setting sheet and CSV.

Hand-calculated first: a fresh store has no fiscal start named, so
the sheet says not set (no calendar assumed, never a default month)
and the CSV is header + one not-set row. Setting April (4) by
"=Lead <3787>" makes the sheet current 4 April with that actor and
no reason recorded. Changing to July (7) by Mona3787 with reason
"=new calendar <3787>" makes it current 7 July; April is gone
because Only the current setting is kept, and the sheet names that
instead of inventing a history. Markup escaped, CSV formula cells
escaped. The Periods Fiscal year section is only a form; who set
the start, when, and why were recorded but shown nowhere.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class FiscalPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_fiscal_setting_same_record_as_screen(self) -> None:
        day = self.day
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Fiscal year", page)
        self.assertIn("/periods/fiscal/print", page)
        self.assertIn("/periods/fiscal.csv", page)

        status, sheet = day.get("/periods/fiscal/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable fiscal-year setting", sheet)
        self.assertIn("not set", sheet)
        self.assertIn("no fiscal calendar is assumed", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, text = day.get("/periods/fiscal.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            [
                "standing",
                "fiscal_start_month",
                "month_name",
                "set_by",
                "set_at",
                "change_reason",
            ],
        )
        self.assertEqual(rows[1], ["not set", "", "", "", "", ""])
        self.assertEqual(len(rows), 2)

        self.store.set_fiscal_start_month(4, actor="=Lead <3787>")
        status, sheet = day.get("/periods/fiscal/print")
        self.assertEqual(status, 200)
        self.assertIn("current", sheet)
        self.assertIn("4", sheet)
        self.assertIn("April", sheet)
        self.assertIn("=Lead &lt;3787&gt;", sheet)
        self.assertIn("none recorded", sheet)
        self.assertIn("Only the current setting is kept", sheet)

        self.store.set_fiscal_start_month(
            7, actor="Mona3787", reason="=new calendar <3787>"
        )
        status, sheet = day.get("/periods/fiscal/print")
        self.assertEqual(status, 200)
        self.assertIn("July", sheet)
        self.assertIn("Mona3787", sheet)
        self.assertIn("=new calendar &lt;3787&gt;", sheet)
        self.assertNotIn("April", sheet)

        status, text = day.get("/periods/fiscal.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], "current")
        self.assertEqual(rows[1][1], "7")
        self.assertEqual(rows[1][2], "July")
        self.assertEqual(rows[1][3], "Mona3787")
        self.assertTrue(rows[1][4])
        self.assertEqual(rows[1][5], "'=new calendar <3787>")


if __name__ == "__main__":
    unittest.main()
