"""Printable wage statement decisions register sheet and CSV.

Hand-calculated first: create a statement 2027-01-04..2027-01-10
EGP by "=Lead <3899>", cancel it by Mona3899 for the reason
"=wrong <3899> period", restore it by Omar3899 ("period
checked"). The register carries decisions 3 = created 1 +
cancelled 1 + restored 1, newest first: Omar3899's restore before
Mona3899's cancel before =Lead <3899>'s creation, each detail as
recorded. Before any decision the register is 0 named empty, CSV
header only. Both read the same wage_statement_created /
wage_statement_cancelled / wage_statement_restored events the
store writes; the pay statements list shows standing only and
restoring clears the cancelled fields.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WageStatementDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def decide(self) -> None:
        statement_id = self.store.create_wage_statement(
            "2027-01-04",
            "2027-01-10",
            "EGP",
            "2",
            created_by="=Lead <3899>",
        )
        self.store.cancel_wage_statement(
            statement_id, reason="=wrong <3899> period", actor="Mona3899"
        )
        self.store.restore_wage_statement(
            statement_id, reason="period checked", actor="Omar3899"
        )

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable wage statement decisions", empty)
        self.assertIn("Decisions 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/wages/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        self.decide()
        status, screen = self.day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("/wages/decisions/print", screen)
        self.assertIn("/wages/decisions.csv", screen)

        status, sheet = self.day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("created 1", sheet)
        self.assertIn("cancelled 1", sheet)
        self.assertIn("restored 1", sheet)
        self.assertLess(sheet.index("Omar3899"), sheet.index("Mona3899"))
        self.assertLess(sheet.index("Mona3899"), sheet.index("=Lead &lt;3899&gt;"))
        self.assertNotIn("=Lead <3899>", sheet)
        self.assertIn("period checked", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/wages/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            [
                "decision",
                "detail",
                "by",
                "when",
                "median_wage_statement_decisions_per_actor",
            ],
        )
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[0] for r in rows[1:]], ["restored", "cancelled", "created"])
        self.assertEqual(
            [r[2] for r in rows[1:]], ["Omar3899", "Mona3899", "'=Lead <3899>"]
        )
        self.assertIn("2027-01-04..2027-01-10 EGP", rows[3][1])


if __name__ == "__main__":
    unittest.main()
