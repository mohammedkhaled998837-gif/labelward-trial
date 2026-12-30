"""Printable quality gate sheet: same report as screen and CSV.

Hand-calculated first: t-1/t-2 agreed, t-3/t-4 disagreed and
adjudicated, so agreement is 2/4 = 50.00% and completion (final
over non-gold tasks) is 4/4 = 100.00%. An agreement gate at 60
fails, a completion gate at 100 passes (at the threshold passes),
and an earlier agreement gate stands withdrawn: standing 2, pass 1,
fail 1, undefined 0, withdrawn 1. A batch with nothing compared has
agreement 0/0, so its gate is undefined, never 0 and never a pass.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGatePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "=gate-print", "classification", LABELS, "csv", result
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

    def test_print_sheet_matches_worked_example(self) -> None:
        store, batch_id = self.store, self.batch_id
        # No gate yet: the sheet says so and invents no threshold.
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate/print")
        self.assertEqual(status, 200)
        self.assertIn("Quality gate sheet", page)
        self.assertIn("No quality gate yet", page)
        self.assertNotIn("<form", page)

        old = store.add_quality_gate(batch_id, "agreement", "40", "=QA lead")
        store.withdraw_quality_gate(batch_id, old, "bar raised", "QA lead")
        store.add_quality_gate(batch_id, "agreement", "60", "=QA lead")
        store.add_quality_gate(batch_id, "completion", "100", "QA lead")
        report = store.quality_gate(batch_id)
        self.assertEqual(
            (
                report["standing"],
                report["passed"],
                report["failed"],
                report["undefined"],
                report["withdrawn"],
            ),
            (2, 1, 1, 0, 1),
        )

        status, screen = self.day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/quality-gate/print", screen)

        status, page = self.day.get(f"/batch/{batch_id}/quality-gate/print")
        self.assertEqual(status, 200)
        for needle in (
            "Quality gate sheet",
            "50.00%",
            "(2/4)",
            "100.00%",
            "(4/4)",
            "60%",
            "fail",
            "pass",
            "withdrawn",
            "Prepared by",
            "Reviewed by",
        ):
            self.assertIn(needle, page)
        for control in ("<form", "<input", "<button", "<select", "<nav"):
            self.assertNotIn(control, page)

        # The CSV carries the same numbers, formula cells escaped.
        status, raw = self.day.get(f"/batch/{batch_id}/quality-gate.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)  # header + 3 gates
        cells = [c for r in rows for c in r]
        self.assertIn("'=QA lead", cells)
        self.assertIn("50.00", cells)
        self.assertIn("100.00", cells)

        status, _ = self.day.get("/batch/999999/quality-gate/print")
        self.assertEqual(status, 404)

    def test_undefined_gate_prints_undefined(self) -> None:
        result = parse_csv("id,text\nu-1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "gate-empty", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.add_quality_gate(batch_id, "agreement", "50", "QA lead")
        status, page = self.day.get(f"/batch/{batch_id}/quality-gate/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        self.assertIn("(0/0)", page)
        self.assertNotIn("0.00%", page)


if __name__ == "__main__":
    unittest.main()
