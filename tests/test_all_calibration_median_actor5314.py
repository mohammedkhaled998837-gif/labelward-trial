"""Median calibration decisions per actor across batches.

Hand first: Lead5314 recorded 3 calibration decisions across
two batches, Dana5314 2, Mona5314 1; sorted 1/2/3 median 2.00
beside Decisions 6. Delta5314 with 4 makes sorted 1/2/3/4
median 2.50 beside Decisions 10. Empty undefined, CSV header
only with the new last column. Unit counts 7/1/7/12 with
unrecorded and blank actors outside: sorted 1/7/7/12 median 7.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.calibration_decisions_print import (
    median_all_calibration_decisions_per_actor,
)
from labelward.store_calibration import CalibrationDecisionRow3957
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(actor: str) -> CalibrationDecisionRow3957:
    return {
        "action": "withdrawn",
        "batch_name": "Batch5314",
        "session_ref": "CAL-5314",
        "external_id": "t-1",
        "old_value": "consensus positive",
        "new_value": "withdrawn",
        "reason": "wrong session",
        "actor": actor,
        "created_at": "2027-01-15T00:00:00+00:00",
    }


class AllCalibrationMedian5314Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, actors: list[str]) -> None:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        items = {
            item["external_id"]: item["id"] for item in self.store.list_items(batch_id)
        }
        entry = self.store.add_calibration_entry(
            batch_id,
            "CAL-5314",
            "2027-01-15",
            "Mona5314",
            items["t-1"],
            "consensus",
            "positive",
            "agreed positive",
            "QA lead",
        )
        for step, actor in enumerate(actors):
            if step % 2 == 0:
                self.store.withdraw_calibration_entry(
                    batch_id, entry, "wrong session", actor
                )
            else:
                self.store.restore_calibration_entry(
                    batch_id, entry, "session confirmed", actor
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_all_calibration_decisions_per_actor([]))
        unit = (
            [row("Alpha5314")] * 7
            + [row("Beta5314")]
            + [row("Gamma5314")] * 7
            + [row("Delta5314")] * 12
            + [row(""), row("   ")]
        )
        self.assertEqual(median_all_calibration_decisions_per_actor(unit), Fraction(7))
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median calibration decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/calibration/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 11)
        self.assertEqual(rows[0][-1], "median_all_calibration_decisions_per_actor")

        self.batch("One5314", ["Lead5314", "Dana5314", "Lead5314", "Mona5314"])
        self.batch("Two5314", ["Lead5314", "Dana5314"])
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median calibration decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/calibration/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self.batch("Delta5314", ["Delta5314"] * 4)
        status, sheet = self.day.get("/calibration/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median calibration decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/calibration/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
