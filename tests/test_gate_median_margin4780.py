"""Median signed margin of standing defined quality gates.

Hand-calculated first: agreement observed 2/4 = 50.00% against a
60% leader threshold is a margin of -10.00 points; completion
observed 4/4 = 100.00% against 90% is +10.00 points. The median
of -10.00 and +10.00 is 0.00 points. Withdrawing the completion
gate leaves only -10.00, so the median is -10.00. A batch whose
only gate is undefined has no median margin, never 0.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay
from tests.test_quality_gate3173 import LABELS


class GateMedianMarginTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "margin-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 4)
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        answers = {
            "t-1": ("positive", "positive"),
            "t-2": ("negative", "negative"),
            "t-3": ("positive", "negative"),
            "t-4": ("negative", "positive"),
        }
        for external, pair in answers.items():
            for labeler, label in zip((sara["id"], omar["id"]), pair, strict=True):
                row = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id=? AND labeler_id=?",
                    (items[external], labeler),
                ).fetchone()
                self.store.submit(int(row["id"]), [{"label": label}])
        self.store.adjudicate(items["t-3"], [{"label": "positive"}], "call", "QA lead")
        self.store.adjudicate(items["t-4"], [{"label": "negative"}], "call", "QA lead")

    def test_median_margin_screen_print_csv(self) -> None:
        store, batch_id = self.store, self.batch_id
        store.add_quality_gate(batch_id, "agreement", "60", "QA lead")
        completion_id = store.add_quality_gate(batch_id, "completion", "90", "QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual(report["median_margin_points"], Decimal("0.00"))
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("median margin 0.00 percentage points", page)
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate/print")
        self.assertEqual(status, 200)
        self.assertIn("Median margin (percentage points)", page)
        self.assertIn("0.00", page)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-gate.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual([r["median_margin_points"] for r in rows], ["0.00", "0.00"])
        store.withdraw_quality_gate(batch_id, completion_id, "later", "QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual(report["median_margin_points"], Decimal("-10.00"))

    def test_undefined_only_has_no_median_margin(self) -> None:
        result = parse_csv("id,text\ne-1,only\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "empty-margin", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.assertIsNone(self.store.quality_gate(batch_id)["median_margin_points"])
        self.store.add_quality_gate(batch_id, "agreement", "90", "QA lead")
        report = self.store.quality_gate(batch_id)
        self.assertEqual(report["undefined"], 1)
        self.assertIsNone(report["median_margin_points"])
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("median margin undefined", page)


if __name__ == "__main__":
    unittest.main()
