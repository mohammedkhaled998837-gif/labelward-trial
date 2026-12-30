"""Printable wage-correction history sheet and CSV for one statement.

Hand-calculated first: statement 2027-04-01..2027-04-30 in
"=EGP <3712>", 2 places. Sara 20 h x 50 = 1000.00 and Omar
10 h x 40 = 400.00, total 1400.00. Correcting Sara to 21 h x 50
moves her pay 1000.00 -> 1050.00 (+50.00); correcting Omar's rate
40 -> 42.5 moves his 400.00 -> 425.00 (+25.00), then his entry is
cancelled and stays named. Sheet and CSV: corrections 2, entries
corrected 2, total change +75.00, header + 2 rows, markup and CSV
formula cells escaped. The companion statement has no corrections:
corrections 0 named empty, header-only CSV. Both read the same
entries and wage_entry_history rows as the statement screen's
Correction history section.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class WageCorrectionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        self.statement = store.create_wage_statement(
            "2027-04-01", "2027-04-30", "=EGP <3712>", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            self.statement, sara["id"], "20", "50", recorded_by="QA lead"
        )
        store.add_wage_entry(
            self.statement, omar["id"], "10", "40", recorded_by="QA lead"
        )
        statement = store.get_wage_statement(self.statement)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1400.00")
        entries = {e["labeler_name"]: e["id"] for e in statement["entries"]}
        store.correct_wage_entry(
            self.statement,
            entries["Sara"],
            "21",
            "50",
            reason="Missed <shift>.",
            actor="=Lead <3712>",
        )
        store.correct_wage_entry(
            self.statement,
            entries["Omar"],
            "10",
            "42.5",
            reason="Rate <agreed>.",
            actor="QA lead",
        )
        store.cancel_wage_entry(
            self.statement, entries["Omar"], reason="Left <early>.", actor="QA lead"
        )
        self.companion = store.create_wage_statement(
            "2027-05-01", "2027-05-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            self.companion, sara["id"], "5", "50", recorded_by="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_corrections_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/wages/{self.statement}")
        self.assertEqual(status, 200)
        self.assertIn("Correction history", page)
        self.assertIn(f"/wages/{self.statement}/corrections/print", page)
        self.assertIn(f"/wages/{self.statement}/corrections.csv", page)

        status, sheet = day.get(f"/wages/{self.statement}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable wage corrections", sheet)
        for text in (
            "Corrections 2",
            "entries corrected 2",
            "+75.00",
            "Sara",
            "1000.00",
            "1050.00",
            "+50.00",
            "Omar",
            "400.00",
            "425.00",
            "+25.00",
            "cancelled",
            "Missed &lt;shift&gt;.",
            "Rate &lt;agreed&gt;.",
            "Left &lt;early&gt;.",
            "=Lead &lt;3712&gt;",
            "=EGP &lt;3712&gt;",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw, _ = day.request("GET", f"/wages/{self.statement}/corrections.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["labeler"], "Sara")
        self.assertEqual(rows[0]["old_hours"], "20")
        self.assertEqual(rows[0]["new_hours"], "21")
        self.assertEqual(rows[0]["old_pay"], "1000.00")
        self.assertEqual(rows[0]["new_pay"], "1050.00")
        self.assertEqual(rows[0]["pay_change"], "50.00")
        self.assertEqual(rows[0]["currency"], "'=EGP <3712>")
        self.assertEqual(rows[0]["actor"], "'=Lead <3712>")
        self.assertEqual(rows[0]["entry_standing"], "active")
        self.assertEqual(rows[1]["labeler"], "Omar")
        self.assertEqual(rows[1]["old_hourly_rate"], "40")
        self.assertEqual(rows[1]["new_hourly_rate"], "42.5")
        self.assertEqual(rows[1]["pay_change"], "25.00")
        self.assertIn("cancelled", rows[1]["entry_standing"])
        # Sara and Omar corrected once each: median 1.00 per entry.
        self.assertEqual(
            [row["median_wage_corrections_per_entry"] for row in rows],
            ["1.00", "1.00"],
        )

    def test_empty_named_and_unknown_404(self) -> None:
        day = self.day
        status, sheet = day.get(f"/wages/{self.companion}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("No entry", sheet)
        status, raw, _ = day.request("GET", f"/wages/{self.companion}/corrections.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.decode().strip().splitlines()), 1)
        for path in (
            "/wages/999999/corrections/print",
            "/wages/999999/corrections.csv",
        ):
            status, _page = day.get(path)
            self.assertEqual(status, 404, path)
