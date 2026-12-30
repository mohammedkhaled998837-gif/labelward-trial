"""Quartiles and IQR of session consensus shares beside the median.

Worked example first: four standing sessions agree on 0/3, 1/3,
2/3, and 3/3 of their entries, so the session shares are 0,
33.33..., 66.66..., and 100 percent and the median is 50.00%.
With the inclusive linear-interpolation definition (Hyndman & Fan
1996, type 7) the first quartile sits at sorted position
1 + 3 * 0.25 = 1.75, a quarter of the way from 0 to 1/3, which is
25.00%; the third quartile sits at position 3.25, a quarter of
the way from 2/3 to 1, which is 75.00%; the interquartile range
is 75.00 - 25.00 = 50.00 percentage points. One standing session
has Q1 = Q3 = its share and a real IQR of 0.00; no standing
session means all three are undefined, never 0.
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


def session(start: int, ref: str, agreed: int) -> list[CalibrationRow]:
    return [
        row(start + i, ref, "consensus" if i < agreed else "discussing")
        for i in range(3)
    ]


class CalibrationIqrTest(unittest.TestCase):
    def test_quartiles_of_session_shares(self) -> None:
        rows = (
            session(1, "CAL-A", 0)
            + session(4, "CAL-B", 1)
            + session(7, "CAL-C", 2)
            + session(10, "CAL-D", 3)
        )
        report = calibration_report(rows, 12)
        self.assertEqual(report["median_session_percent_consensus"], Decimal("50.00"))
        self.assertEqual(report["q1_session_percent_consensus"], Decimal("25.00"))
        self.assertEqual(report["q3_session_percent_consensus"], Decimal("75.00"))
        self.assertEqual(report["iqr_session_percent_consensus"], Decimal("50.00"))
        parsed = list(csv.DictReader(io.StringIO(calibration_csv(report))))
        self.assertEqual({r["q1_session_percent_consensus"] for r in parsed}, {"25.00"})
        self.assertEqual({r["q3_session_percent_consensus"] for r in parsed}, {"75.00"})
        self.assertEqual(
            {r["iqr_session_percent_consensus"] for r in parsed}, {"50.00"}
        )

    def test_one_session_and_empty(self) -> None:
        report = calibration_report(session(1, "CAL-A", 1), 3)
        self.assertEqual(report["q1_session_percent_consensus"], Decimal("33.33"))
        self.assertEqual(report["q3_session_percent_consensus"], Decimal("33.33"))
        self.assertEqual(report["iqr_session_percent_consensus"], Decimal("0.00"))
        empty = calibration_report([], 0)
        self.assertIsNone(empty["q1_session_percent_consensus"])
        self.assertIsNone(empty["q3_session_percent_consensus"])
        self.assertIsNone(empty["iqr_session_percent_consensus"])
        withdrawn = calibration_report(
            [{**r, "withdrawn": True} for r in session(1, "CAL-A", 3)], 3
        )
        self.assertIsNone(withdrawn["iqr_session_percent_consensus"])

    def test_screen_and_print_show_iqr(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nc-1,one\nc-2,two\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "calibration-iqr-batch", "classification", LABELS, "csv", result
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
            # Shares 100.00 and 0.00: Q1 = 25.00, Q3 = 75.00, IQR = 50.00.
            for path in (
                f"/batch/{batch_id}/calibration",
                f"/batch/{batch_id}/calibration/print",
            ):
                status, body = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("session consensus quartiles 25.00% to 75.00%", body)
                self.assertIn("interquartile range 50.00 percentage points", body)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
