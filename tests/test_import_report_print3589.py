"""Printable import-report sheet.

Hand-calculated first: a 4-row CSV whose last row (line 5, id A4) has
empty text, so records 4 read / 3 imported / 1 rejected and
annotations 4 read / 3 imported / 1 rejected / 0 cancelled, with the
one error naming line 5. An all-wrong file prints 0 imported, never
success.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ImportReportPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        content = (
            "id,text,label,annotator\n"
            "A1,good one,positive,Sara\n"
            "A2,bad one,negative,Omar\n"
            "A3,markup <x>,positive,Sara\n"
            "A4,,positive,Sara\n"
        )
        result = parse_csv(content, LABELS)
        batch_id, report_id = self.store.create_batch_from_import(
            "=import <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.report_id = report_id

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_report_as_screen_and_csv(self) -> None:
        day, report_id = self.day, self.report_id
        report = self.store.get_import_report(report_id)
        assert report is not None
        self.assertEqual(
            (
                report["records_read"],
                report["records_imported"],
                report["records_rejected"],
                report["annotations_read"],
                report["annotations_imported"],
                report["annotations_rejected"],
                report["annotations_cancelled"],
            ),
            (4, 3, 1, 4, 3, 1, 0),
        )
        status, page = day.get(f"/import-report/{report_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/import-report/{report_id}/print", page)
        self.assertIn(f"/import-report/{report_id}.csv", page)
        status, sheet = day.get(f"/import-report/{report_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable import report", sheet)
        self.assertIn("=import &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("4 records read, 3 imported, 1 rejected", sheet)
        self.assertIn("line 5 (id A4)", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get(f"/import-report/{report_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            (
                rows[0]["batch_name"],
                rows[0]["records_read"],
                rows[0]["records_imported"],
                rows[0]["records_rejected"],
                rows[0]["annotations_read"],
                rows[0]["annotations_imported"],
                rows[0]["annotations_rejected"],
                rows[0]["annotations_cancelled"],
            ),
            ("'=import <batch>", "4", "3", "1", "4", "3", "1", "0"),
        )
        self.assertIn("line 5 (id A4)", rows[0]["errors"])

    def test_nothing_imported_and_unknown(self) -> None:
        result = parse_csv("id,text\nB1,\n", LABELS)
        batch_id, report_id = self.store.create_batch_from_import(
            "all-wrong", "classification", LABELS, "csv", result
        )
        self.assertIsNone(batch_id)
        status, sheet = self.day.get(f"/import-report/{report_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Nothing was imported", sheet)
        self.assertIn("0 imported", sheet)
        self.assertNotIn("<form", sheet)
        status, _ = self.day.get("/import-report/999999/print")
        self.assertEqual(status, 404)
        status, _ = self.day.get("/import-report/999999.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
