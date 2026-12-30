"""Median imported records per standing import report (sheet 5357).

Hand-calculated first: standing reports imported 3 (Alpha5357),
1 (Beta5357) and 2 (Gamma5357); Delta5357 imported 4 and then its
batch is deleted, so its report is reversed and outside. Sorted
standing counts 1/2/3, the median is 2.00 beside Reports 4,
Standing 3, Reversed 1 and Imported 6, on the printable register
and every CSV row. Adding standing Epsilon5357 with 4 imported
makes counts 1/2/3/4 and the median (2 + 3) / 2 = 2.50 beside
Reports 5, Standing 4 and Imported 10. A standing report that
imported nothing counts its recorded zero: adding Zeta5357 with
0 imported makes counts 0/1/2/3/4 and the median 2.00 again.
No standing report is undefined, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.import_reports_print import (
    median_imported_per_standing_report,
    median_imported_per_standing_report_text,
)
from labelward.store_batches_types import ImportReportRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _report(imported: int, reversed_at: str | None) -> ImportReportRow:
    return cast(
        ImportReportRow,
        {"records_imported": imported, "reversed_at": reversed_at},
    )


class ImportReportsMedianImported5357Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, count: int) -> int:
        lines = ["id,text"] + [f"t-{n},task {n}" for n in range(1, count + 1)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _sheet_and_rows(self) -> tuple[str, list[list[str]]]:
        status, sheet = self.day.get("/import-reports/print")
        self.assertEqual(status, 200)
        status, raw = self.day.get("/import-reports.csv")
        self.assertEqual(status, 200)
        return sheet, list(csv.reader(io.StringIO(raw)))

    def test_median_imported_per_standing_report(self) -> None:
        self.assertIsNone(median_imported_per_standing_report([]))
        self.assertEqual(median_imported_per_standing_report_text([]), "undefined")
        self.assertIsNone(
            median_imported_per_standing_report([_report(4, "2027-01-01")])
        )
        self.assertEqual(
            median_imported_per_standing_report(
                [_report(3, None), _report(1, None), _report(2, None)]
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_imported_per_standing_report_text(
                [
                    _report(3, None),
                    _report(1, None),
                    _report(2, None),
                    _report(4, None),
                    _report(100, "2027-01-01"),
                ]
            ),
            "2.50",
        )

        sheet, rows = self._sheet_and_rows()
        self.assertIn("Reports 0", sheet)
        self.assertIn("Median imported per standing report: undefined", sheet)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 15)
        self.assertEqual(rows[0][-1], "median_imported_per_standing_report")

        self._import("Alpha5357", 3)
        self._import("Beta5357", 1)
        self._import("Gamma5357", 2)
        delta = self._import("Delta5357", 4)
        self.store.delete_batch(delta, "Delta5357")

        sheet, rows = self._sheet_and_rows()
        self.assertIn("Reports 4", sheet)
        self.assertIn("Standing 3", sheet)
        self.assertIn("Reversed 1", sheet)
        self.assertIn("Imported 6", sheet)
        self.assertIn("Median imported per standing report: 2.00", sheet)
        self.assertEqual(len(rows), 1 + 4)
        self.assertTrue(all(len(row) == 15 for row in rows))
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})

        self._import("Epsilon5357", 4)

        sheet, rows = self._sheet_and_rows()
        self.assertIn("Reports 5", sheet)
        self.assertIn("Standing 4", sheet)
        self.assertIn("Imported 10", sheet)
        self.assertIn("Median imported per standing report: 2.50", sheet)
        self.assertEqual(len(rows), 1 + 5)
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.50"})

        result = parse_csv("id,text\nz-1,\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "Zeta5357", "classification", LABELS, "csv", result
        )
        self.assertIsNone(batch_id)

        sheet, rows = self._sheet_and_rows()
        self.assertIn("Reports 6", sheet)
        self.assertIn("Standing 5", sheet)
        self.assertIn("Nothing imported 1", sheet)
        self.assertIn("Imported 10", sheet)
        self.assertIn("Median imported per standing report: 2.00", sheet)
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})


if __name__ == "__main__":
    unittest.main()
