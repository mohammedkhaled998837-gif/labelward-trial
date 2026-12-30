"""Printable issued reports register and CSV (Periods screen).

Hand-calculated first: empty register is 0 named, CSV header only.
Fiscal start January; issue month 2026-12 v1 by "=Lead <3810>" on
2027-01-05, withdraw v1 by Mona3810 for "=wrong <3810>", re-issue
v2 by Mona3810 on 2027-01-06. The register then holds 2 versions
in screen order (v1 withdrawn first, v2 issued), issued 1 and
withdrawn 1, markup escaped, CSV header + 2 rows with the formula
issuer escaped. Both read the same list_issued_periods rows as
the Periods screen; each version's own sheet already prints.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class IssuedReportsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_issued_reports_register_same_record(self) -> None:
        day = self.day
        store = self.store
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Issued reports", page)
        self.assertIn("/periods/issued/print", page)
        self.assertIn("/periods/issued.csv", page)

        # Empty register first: 0 named, CSV header only.
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable issued reports", sheet)
        self.assertIn("Issued reports 0", sheet)
        self.assertIn("No report has been issued yet", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)

        store.set_fiscal_start_month(1, actor="QA lead")
        v1 = store.issue_period(
            "month",
            "2026-12",
            issuer="=Lead <3810>",
            issued_date="2027-01-05",
            note="first close",
        )
        assert v1 is not None
        self.assertEqual(v1["version_no"], 1)
        store.withdraw_issued_period(v1["id"], "=wrong <3810>", "Mona3810")
        v2 = store.issue_period(
            "month",
            "2026-12",
            issuer="Mona3810",
            issued_date="2027-01-06",
            note="corrected close",
            reason="v1 withdrawn",
        )
        assert v2 is not None
        self.assertEqual(v2["version_no"], 2)

        # Screen matches the worked example before the sheet.
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("withdrawn", page)
        self.assertIn("v2", page)

        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Issued reports 2", sheet)
        self.assertIn("issued 1", sheet)
        self.assertIn("withdrawn 1", sheet)
        self.assertIn("=Lead &lt;3810&gt;", sheet)
        self.assertIn("Mona3810", sheet)
        self.assertIn("=wrong &lt;3810&gt;", sheet)
        self.assertIn("2026-12", sheet)
        # Screen order: v1 before v2.
        self.assertLess(sheet.index("v1"), sheet.index("v2"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)

        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 2)
        self.assertEqual(rows[1][3], "1")
        self.assertEqual(rows[1][4], "withdrawn")
        self.assertEqual(rows[2][3], "2")
        self.assertEqual(rows[2][4], "issued")
        self.assertIn("'=Lead <3810>", raw)


if __name__ == "__main__":
    unittest.main()
