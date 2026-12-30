"""Batch quality gate: leader threshold, pass/fail from batch data.

Hand-calculated first: t-1/t-2 agreed, t-3/t-4 disagreed and
adjudicated. Agreement 2/4 = 50.00%; a 60% agreement gate fails,
corrected to 50% it passes (at threshold passes). Completion:
4 final of 4 tasks = 100.00%; a 100% completion gate passes.
An empty batch has agreement undefined, never 0 or pass.
"""

import csv
import io
import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "gate-batch", "classification", LABELS, "csv", result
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
        self.store.adjudicate(
            items["t-3"], [{"label": "positive"}], "lead call", "QA lead"
        )
        self.store.adjudicate(
            items["t-4"], [{"label": "negative"}], "lead call", "QA lead"
        )

    def test_gate_pass_fail_correct_withdraw(self) -> None:
        store, batch_id = self.store, self.batch_id
        gate_id = store.add_quality_gate(batch_id, "agreement", "60", "=QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual(
            (report["standing"], report["passed"], report["failed"]), (1, 0, 1)
        )
        row = report["rows"][0]
        self.assertEqual(str(row["observed_percent"]), "50.00")
        self.assertEqual((row["numerator"], row["denominator"]), (2, 4))
        self.assertEqual(row["verdict"], "fail")
        with self.assertRaises(StoreError):
            store.add_quality_gate(batch_id, "agreement", "10", "QA lead")
        with self.assertRaises(StoreError):
            store.add_quality_gate(batch_id, "", "10", "QA lead")
        with self.assertRaises(StoreError):
            store.add_quality_gate(batch_id, "completion", "101", "QA lead")
        store.correct_quality_gate(
            batch_id, gate_id, "agreement", "50", "client bar", "=QA lead"
        )
        report = store.quality_gate(batch_id)
        self.assertEqual((report["passed"], report["failed"]), (1, 0))
        self.assertEqual(report["rows"][0]["verdict"], "pass")
        store.add_quality_gate(batch_id, "completion", "100", "QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual((report["standing"], report["passed"]), (2, 2))
        completion = [r for r in report["rows"] if r["basis"] == "completion"][0]
        self.assertEqual(str(completion["observed_percent"]), "100.00")
        store.withdraw_quality_gate(batch_id, gate_id, "superseded", "QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual((report["standing"], report["withdrawn"]), (1, 1))
        with self.assertRaises(StoreError):
            store.correct_quality_gate(
                batch_id, gate_id, "agreement", "40", "x", "QA lead"
            )
        store.restore_quality_gate(batch_id, gate_id, "bar stands", "QA lead")
        self.assertEqual(store.quality_gate(batch_id)["standing"], 2)
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("Quality gate", page)
        self.assertIn("50.00%", page)
        self.assertIn("pass", page)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-gate.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertIn("'=QA lead", [c for r in rows for c in r])

    def test_archived_batch_refuses_gate_writes(self) -> None:
        store, batch_id = self.store, self.batch_id
        gate_id = store.add_quality_gate(batch_id, "agreement", "50", "QA lead")
        done_id = store.add_quality_gate(batch_id, "completion", "100", "QA lead")
        store.withdraw_quality_gate(batch_id, done_id, "later", "QA lead")
        store.archive_batch(batch_id, "QA lead", "delivered")
        writes: tuple[Callable[[], object], ...] = (
            lambda: store.add_quality_gate(batch_id, "completion", "90", "QA lead"),
            lambda: store.correct_quality_gate(
                batch_id, gate_id, "agreement", "40", "x", "QA lead"
            ),
            lambda: store.withdraw_quality_gate(batch_id, gate_id, "x", "QA lead"),
            lambda: store.restore_quality_gate(batch_id, done_id, "x", "QA lead"),
        )
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))
        report = store.quality_gate(batch_id)
        self.assertEqual((report["standing"], report["withdrawn"]), (1, 1))
        store.restore_batch(batch_id, "QA lead", "client follow-up")
        store.correct_quality_gate(
            batch_id, gate_id, "agreement", "40", "client bar", "QA lead"
        )
        self.assertEqual(
            str(store.quality_gate(batch_id)["rows"][0]["threshold_percent"]), "40"
        )

    def test_empty_batch_undefined(self) -> None:
        result = parse_csv("id,text\ne-1,only\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "empty-gate", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.add_quality_gate(batch_id, "agreement", "90", "QA lead")
        row = self.store.quality_gate(batch_id)["rows"][0]
        self.assertIsNone(row["observed_percent"])
        self.assertEqual(row["verdict"], "undefined")


if __name__ == "__main__":
    unittest.main()
