"""Imported share of records read beside the import counts.

Hand-calculated first: a 4-row CSV whose last row has empty
text, so 4 read / 3 imported / 1 rejected and the imported
share is 3/4 = 75.00% on the report screen, the printable
sheet and the CSV row. An all-wrong file (1 read, 0 imported)
is a true 0.00%, no records read is undefined, never 0, and
1/160 = 0.625 rounds half-up to 0.63. No target share is set.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_common import imported_share_percent
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ImportedShareTest(unittest.TestCase):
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
            "Batch 4952", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.report_id = report_id

    def tearDown(self) -> None:
        self.day.close()

    def test_share_screen_print_csv(self) -> None:
        day, report_id = self.day, self.report_id
        status, page = day.get(f"/import-report/{report_id}")
        self.assertEqual(status, 200)
        self.assertIn("Imported share 75.00%", page)
        status, sheet = day.get(f"/import-report/{report_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Imported share 75.00%", sheet)
        status, raw = day.get(f"/import-report/{report_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["imported_share_percent"], "75.00")
        status, raw = day.get("/import-reports.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["imported_share_percent"], "75.00")

    def test_true_zero_and_undefined(self) -> None:
        result = parse_csv("id,text\nB1,\n", LABELS)
        batch_id, report_id = self.store.create_batch_from_import(
            "all-wrong 4952", "classification", LABELS, "csv", result
        )
        self.assertIsNone(batch_id)
        status, page = self.day.get(f"/import-report/{report_id}")
        self.assertEqual(status, 200)
        self.assertIn("Imported share 0.00%", page)
        status, raw = self.day.get(f"/import-report/{report_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["imported_share_percent"], "0.00")
        self.assertIsNone(imported_share_percent(0, 0))
        self.assertEqual(imported_share_percent(1, 160), Decimal("0.63"))


if __name__ == "__main__":
    unittest.main()
