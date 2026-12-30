"""Median standing entries per calibration session.

Worked example first: CAL-A stands on 2 entries, CAL-B on 4, and
CAL-C on 9, beside 15 standing entries in total. The session sizes
sorted are 2, 4, 9, so the median session holds 4.00 entries. A
fourth session CAL-D with 1 entry makes the sizes 1, 2, 4, 9 and
the median the mean of the two middle sizes, (2 + 4) / 2 = 3.00.
A session whose entries are all withdrawn is not a standing
session and stays out; no standing session means the median is
undefined, never 0.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.calibration import CalibrationRow, calibration_csv, calibration_report
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(row_id: int, ref: str, withdrawn: bool = False) -> CalibrationRow:
    return {
        "id": row_id,
        "session_ref": ref,
        "session_date": "2027-01-15",
        "facilitator": "Mona",
        "item_id": row_id,
        "external_id": f"c-{row_id}",
        "outcome": "consensus",
        "agreed_label": "positive",
        "note": "discussed",
        "withdrawn": withdrawn,
    }


class CalibrationMedianSessionEntriesTest(unittest.TestCase):
    def test_median_of_session_sizes(self) -> None:
        rows = (
            [row(i, "CAL-A") for i in range(1, 3)]
            + [row(i, "CAL-B") for i in range(3, 7)]
            + [row(i, "CAL-C") for i in range(7, 16)]
            + [row(16, "CAL-OLD", withdrawn=True)]
        )
        report = calibration_report(rows, 15)
        self.assertEqual(report["standing"], 15)
        self.assertEqual(report["sessions"], 3)
        self.assertEqual(report["median_session_entries"], Decimal("4.00"))
        parsed = list(csv.DictReader(io.StringIO(calibration_csv(report))))
        self.assertEqual({r["median_session_entries"] for r in parsed}, {"4.00"})

    def test_even_sessions_and_empty(self) -> None:
        rows = (
            [row(i, "CAL-A") for i in range(1, 3)]
            + [row(i, "CAL-B") for i in range(3, 7)]
            + [row(i, "CAL-C") for i in range(7, 16)]
            + [row(16, "CAL-D")]
        )
        report = calibration_report(rows, 16)
        self.assertEqual(report["median_session_entries"], Decimal("3.00"))
        empty = calibration_report([], 0)
        self.assertIsNone(empty["median_session_entries"])
        withdrawn = calibration_report([row(1, "CAL-A", withdrawn=True)], 1)
        self.assertIsNone(withdrawn["median_session_entries"])

    def test_screen_and_print_show_median(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nc-1,one\nc-2,two\nc-3,three\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "calibration-session-entries-batch",
                "classification",
                LABELS,
                "csv",
                result,
            )
            assert isinstance(batch_id, int)
            items = {r["external_id"]: r["id"] for r in day.store.list_items(batch_id)}
            for ref, external_id in (
                ("CAL-A", "c-1"),
                ("CAL-B", "c-2"),
                ("CAL-B", "c-3"),
            ):
                day.store.add_calibration_entry(
                    batch_id,
                    ref,
                    "2027-01-15",
                    "Mona",
                    items[external_id],
                    "consensus",
                    "positive",
                    "agreed",
                    "QA lead",
                )
            # Session sizes 1 and 2: median (1 + 2) / 2 = 1.50 entries.
            for path in (
                f"/batch/{batch_id}/calibration",
                f"/batch/{batch_id}/calibration/print",
            ):
                status, body = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("median session entries 1.50", body)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
