"""Printable wage entry decisions register sheet and CSV.

Hand-calculated first: statement 2027-01-04..2027-01-10 EGP,
2 places. Sara3914 20 h x 50 = 1000.00 added by "=Lead <3914>";
Omar3914 10 h x 40 = 400.00 added by Dana3914; Sara corrected to
21 h (1050.00) by Mona3914; Omar cancelled by Dana3914, then
restored by Karim3914. The register carries decisions 5 = added 2
+ corrected 1 + cancelled 1 + restored 1, newest first Karim3914,
Dana3914 (cancel), Mona3914, Dana3914 (add), =Lead <3914>, each
detail as recorded. Before any decision the register is 0 named
empty, CSV header only. Both read the same wage_entry_added /
wage_entry_corrected / wage_entry_cancelled / wage_entry_restored
events the store writes; the statement screen shows standing
entries and restoring clears the cancelled fields, and the
corrections sheet covers one statement's corrections only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WageEntryDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def decide(self) -> None:
        store = self.store
        sara, _ = store.add_labeler("Sara3914")
        omar, _ = store.add_labeler("Omar3914")
        statement_id = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        sara_entry = store.add_wage_entry(
            statement_id, sara["id"], "20", "50", recorded_by="=Lead <3914>"
        )
        omar_entry = store.add_wage_entry(
            statement_id, omar["id"], "10", "40", recorded_by="Dana3914"
        )
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1400.00")
        store.correct_wage_entry(
            statement_id,
            sara_entry,
            "21",
            "50",
            reason="missed shift",
            actor="Mona3914",
        )
        store.cancel_wage_entry(
            statement_id, omar_entry, reason="left early", actor="Dana3914"
        )
        store.restore_wage_entry(
            statement_id, omar_entry, reason="still on team", actor="Karim3914"
        )
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1450.00")

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable wage entry decisions", empty)
        self.assertIn("Decisions 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        self.decide()
        status, screen = self.day.get("/wages")
        self.assertEqual(status, 200)
        self.assertIn("/wages/entry-decisions/print", screen)
        self.assertIn("/wages/entry-decisions.csv", screen)

        status, sheet = self.day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 5", sheet)
        self.assertIn("added 2", sheet)
        self.assertIn("corrected 1", sheet)
        self.assertIn("cancelled 1", sheet)
        self.assertIn("restored 1", sheet)
        self.assertLess(sheet.index("Karim3914"), sheet.index("left early"))
        self.assertLess(sheet.index("left early"), sheet.index("Mona3914"))
        self.assertLess(sheet.index("Mona3914"), sheet.index("Omar3914 10 h"))
        self.assertLess(sheet.index("Omar3914 10 h"), sheet.index("=Lead &lt;3914&gt;"))
        self.assertNotIn("=Lead <3914>", sheet)
        self.assertIn("still on team", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            [
                "decision",
                "detail",
                "by",
                "when",
                "median_wage_entry_decisions_per_actor",
            ],
        )
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 5)
        self.assertEqual(len(rows), 6)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["restored", "cancelled", "corrected", "added", "added"],
        )
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Karim3914", "Dana3914", "Mona3914", "Dana3914", "'=Lead <3914>"],
        )
        self.assertIn("Sara3914 20 h", rows[5][1])


if __name__ == "__main__":
    unittest.main()
