"""Median session consensus share beside the batch share.

Worked example first: CAL-A agrees on both its tasks (2/2 =
100.00%), CAL-B agrees on one of two (1/2 = 50.00%), CAL-C agrees
on none of four (0/4 = 0.00%). The batch share weights every entry
equally: 3/8 = 37.50%. The median session share weights every
session equally: the middle of 100, 50, 0 is 50.00%, so the
typical session agreed more than the entry-weighted batch share
says. With only CAL-A and CAL-B standing the median is the mean of
the two middle shares, (100 + 50) / 2 = 75.00%. No standing
session means the median is undefined, never 0.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.calibration import CalibrationRow, calibration_csv, calibration_report
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(row_id: int, ref: str, outcome: str) -> CalibrationRow:
    return {
        "id": row_id,
        "session_ref": ref,
        "session_date": "2027-01-15",
        "facilitator": "Mona",
        "item_id": row_id,
        "external_id": f"c-{row_id}",
        "outcome": outcome,
        "agreed_label": "positive" if outcome == "consensus" else None,
        "note": "discussed",
        "withdrawn": False,
    }


class CalibrationMedianTest(unittest.TestCase):
    def test_median_of_session_shares(self) -> None:
        rows = (
            [row(1, "CAL-A", "consensus"), row(2, "CAL-A", "consensus")]
            + [row(3, "CAL-B", "consensus"), row(4, "CAL-B", "discussing")]
            + [row(i, "CAL-C", "discussing") for i in range(5, 9)]
        )
        report = calibration_report(rows, 8)
        self.assertEqual(report["percent_tasks_discussed"], Decimal("100.00"))
        self.assertEqual(report["percent_consensus"], Decimal("37.50"))
        self.assertEqual(report["median_session_percent_consensus"], Decimal("50.00"))
        parsed = list(csv.DictReader(io.StringIO(calibration_csv(report))))
        self.assertEqual(
            {r["median_session_percent_consensus"] for r in parsed}, {"50.00"}
        )

    def test_even_sessions_and_empty(self) -> None:
        rows = [
            row(1, "CAL-A", "consensus"),
            row(2, "CAL-A", "consensus"),
            row(3, "CAL-B", "consensus"),
            row(4, "CAL-B", "discussing"),
        ]
        report = calibration_report(rows, 4)
        self.assertEqual(report["median_session_percent_consensus"], Decimal("75.00"))
        empty = calibration_report([], 0)
        self.assertIsNone(empty["median_session_percent_consensus"])
        withdrawn = calibration_report(
            [{**row(1, "CAL-A", "consensus"), "withdrawn": True}], 1
        )
        self.assertIsNone(withdrawn["median_session_percent_consensus"])

    def test_screen_and_print_show_median(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nc-1,one\nc-2,two\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "calibration-median-batch", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            items = {r["external_id"]: r["id"] for r in day.store.list_items(batch_id)}
            day.store.add_calibration_entry(
                batch_id,
                "CAL-A",
                "2027-01-15",
                "Mona",
                items["c-1"],
                "consensus",
                "positive",
                "agreed",
                "QA lead",
            )
            day.store.add_calibration_entry(
                batch_id,
                "CAL-B",
                "2027-01-15",
                "Mona",
                items["c-2"],
                "discussing",
                None,
                "open",
                "QA lead",
            )
            # Sessions 100.00 and 0.00: median (100 + 0) / 2 = 50.00%.
            for path in (
                f"/batch/{batch_id}/calibration",
                f"/batch/{batch_id}/calibration/print",
            ):
                status, body = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("median session consensus share 50.00%", body)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
