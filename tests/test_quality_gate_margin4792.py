"""Quality gate margin: observed percent minus the leader threshold.

Hand-calculated first: agreement is 2/4 = 50.00%, so a 60% gate
has margin 50.00 - 60 = -10.00 percentage points and fails.
Completion is 4/4 = 100.00%, so an 87.5% gate has margin
100.00 - 87.5 = +12.50 points and passes. Correcting the agreement
threshold to 50 makes the margin 0.00 and passes at the threshold.
A batch with nothing compared has no observed percent, so its
margin is undefined, never zero.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGateMarginTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "gate-margin", "classification", LABELS, "csv", result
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

    def test_margin_screen_print_and_csv(self) -> None:
        store, batch_id = self.store, self.batch_id
        gate_id = store.add_quality_gate(batch_id, "agreement", "60", "QA lead")
        store.add_quality_gate(batch_id, "completion", "87.5", "QA lead")
        rows = {row["basis"]: row for row in store.quality_gate(batch_id)["rows"]}
        self.assertEqual(rows["agreement"]["margin_points"], Decimal("-10.00"))
        self.assertEqual(rows["agreement"]["verdict"], "fail")
        self.assertEqual(rows["completion"]["margin_points"], Decimal("12.50"))
        self.assertEqual(rows["completion"]["verdict"], "pass")

        for path in (
            f"/batch/{batch_id}/quality-gate",
            f"/batch/{batch_id}/quality-gate/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Margin", page)
            self.assertIn("-10.00 points", page)
            self.assertIn("+12.50 points", page)
            self.assertIn("observed percent minus", page)

        status, raw = self.day.get(f"/batch/{batch_id}/quality-gate.csv")
        self.assertEqual(status, 200)
        csv_rows = list(csv.DictReader(io.StringIO(raw)))
        margins = {row["basis"]: row["margin_points"] for row in csv_rows}
        self.assertEqual(margins, {"agreement": "-10.00", "completion": "12.50"})

        store.correct_quality_gate(
            batch_id, gate_id, "agreement", "50", "client bar", "QA lead"
        )
        corrected = {row["basis"]: row for row in store.quality_gate(batch_id)["rows"]}[
            "agreement"
        ]
        self.assertEqual(corrected["margin_points"], Decimal("0.00"))
        self.assertEqual(corrected["verdict"], "pass")

    def test_undefined_observed_has_undefined_margin(self) -> None:
        result = parse_csv("id,text\ne-1,only\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "gate-margin-empty", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.add_quality_gate(batch_id, "agreement", "90", "QA lead")
        row = self.store.quality_gate(batch_id)["rows"][0]
        self.assertIsNone(row["observed_percent"])
        self.assertIsNone(row["margin_points"])
        self.assertEqual(row["verdict"], "undefined")

        status, page = self.day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        self.assertNotIn("0.00 points", page)

        status, raw = self.day.get(f"/batch/{batch_id}/quality-gate.csv")
        self.assertEqual(status, 200)
        csv_row = list(csv.DictReader(io.StringIO(raw)))[0]
        self.assertEqual(csv_row["margin_points"], "")


if __name__ == "__main__":
    unittest.main()
