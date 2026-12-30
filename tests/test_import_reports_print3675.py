"""Printable import-reports list sheet.

Hand-calculated first: three import reports. =Alpha3675 csv, 3 clean
tasks: read 3, imported 3, rejected 0, standing. <Beta> csv, 2 clean
tasks: read 2, imported 2, rejected 0, then the batch is deleted so
the report is reversed and outside the standing sums. Gamma csv,
2 rows with empty text: read 2, imported 0, rejected 2, nothing
imported and named as such. Totals: reports 3, standing 2, reversed
1, nothing imported 1; standing sums read 5 (3+2), imported 3,
rejected 2. The sheet carries every report (the home screen shows
only the latest 10), markup escaped; the CSV carries the same three
rows with the formula name escaped as '=Alpha3675.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ImportReportsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        clean = parse_csv("id,text\na-1,one\na-2,two\na-3,three\n", LABELS)
        self.assertFalse(clean["errors"])
        batch_id, _ = store.create_batch_from_import(
            "=Alpha3675", "classification", LABELS, "csv", clean
        )
        assert isinstance(batch_id, int)
        beta = parse_csv("id,text\nb-1,one\nb-2,two\n", LABELS)
        self.assertFalse(beta["errors"])
        beta_id, _ = store.create_batch_from_import(
            "<Beta>", "classification", LABELS, "csv", beta
        )
        assert isinstance(beta_id, int)
        store.delete_batch(beta_id, "<Beta>")
        gamma = parse_csv("id,text\ng-1,\ng-2,\n", LABELS)
        self.assertEqual(len(gamma["items"]), 0)
        gamma_batch, _ = store.create_batch_from_import(
            "Gamma", "classification", LABELS, "csv", gamma
        )
        self.assertIsNone(gamma_batch)

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_reports_as_screen_and_csv(self) -> None:
        day = self.day
        reports = self.day.store.list_import_reports(10)
        self.assertEqual(len(reports), 3)
        self.assertEqual(self.day.store.count_import_reports(), 3)
        status, page = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("/import-reports/print", page)
        self.assertIn("/import-reports.csv", page)
        self.assertIn("=Alpha3675", page)
        status, sheet = day.get("/import-reports/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable import reports", sheet)
        self.assertIn("Reports 3", sheet)
        self.assertIn("Standing 2", sheet)
        self.assertIn("Reversed 1", sheet)
        self.assertIn("Nothing imported 1", sheet)
        self.assertIn("Read 5", sheet)
        self.assertIn("Imported 3", sheet)
        self.assertIn("Rejected 2", sheet)
        self.assertIn("=Alpha3675", sheet)
        self.assertIn("&lt;Beta&gt;", sheet)
        self.assertNotIn("<Beta>", sheet)
        self.assertIn("reversed", sheet)
        self.assertIn("nothing imported", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/import-reports.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        by_name = {row[1]: row for row in rows[1:]}
        alpha = by_name["'=Alpha3675"]
        self.assertEqual(alpha[5:8], ["3", "3", "0"])
        self.assertEqual(alpha[8], "100.00")
        self.assertEqual(alpha[11], "standing")
        beta = by_name["<Beta>"]
        self.assertEqual(beta[5:8], ["2", "2", "0"])
        self.assertEqual(beta[8], "100.00")
        self.assertEqual(beta[11], "reversed")
        gamma = by_name["Gamma"]
        self.assertEqual(gamma[5:8], ["2", "0", "2"])
        self.assertEqual(gamma[8], "0.00")
        self.assertEqual(gamma[11], "nothing imported")

    def test_empty_named(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/import-reports/print")
            self.assertEqual(status, 200)
            self.assertIn("Reports 0", sheet)
            self.assertIn("No imports yet.", sheet)
            status, raw = empty.get("/import-reports.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.strip().splitlines()), 1)
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
