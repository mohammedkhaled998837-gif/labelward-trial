"""Printable calibration decisions register and CSV.

Hand-calculated first: batch with p-1..p-3; session CAL-3957
records p-1 consensus positive and p-2 discussing. Correcting p-2
to consensus negative by "=Lead <3957>" (reason "=guideline
<3957> clarified"), withdrawing p-1 by Mona3957 (wrong session),
then restoring p-1 by Karim3957 (session confirmed) gives
Decisions 3 = Corrected 1 + Withdrawn 1 + Restored 1, newest
first. The calibration sheet prints current entries only, so who
corrected, withdrew or restored an entry and why lives only here.
An empty register names Decisions 0 and its CSV is header only.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationDecisionsPrint3957Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\np-1,one\np-2,two\np-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-decisions-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def test_register_matches_hand_calc(self) -> None:
        day, store, batch_id = self.day, self.store, self.batch_id

        # Empty first: named zero, CSV header only, no form.
        status, sheet = day.get("/calibration/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable calibration decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No calibration decision has been recorded", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = day.get("/calibration/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        # The batch Calibration screen links the register.
        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn("/calibration/decisions/print", page)
        self.assertIn("/calibration/decisions.csv", page)

        p1 = store.add_calibration_entry(
            batch_id,
            "CAL-3957",
            "2027-01-15",
            "Mona3957",
            self.items["p-1"],
            "consensus",
            "positive",
            "agreed positive",
            "QA lead",
        )
        p2 = store.add_calibration_entry(
            batch_id,
            "CAL-3957",
            "2027-01-15",
            "Mona3957",
            self.items["p-2"],
            "discussing",
            None,
            "boundary open",
            "QA lead",
        )
        store.correct_calibration_entry(
            batch_id,
            p2,
            "CAL-3957",
            "2027-01-15",
            "Mona3957",
            self.items["p-2"],
            "consensus",
            "negative",
            "boundary settled negative",
            "=guideline <3957> clarified",
            "=Lead <3957>",
        )
        store.withdraw_calibration_entry(batch_id, p1, "wrong session", "Mona3957")
        store.restore_calibration_entry(batch_id, p1, "session confirmed", "Karim3957")

        status, sheet = day.get("/calibration/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("calibration-decisions-batch", sheet)
        self.assertIn("CAL-3957", sheet)
        self.assertIn("p-1", sheet)
        self.assertIn("p-2", sheet)
        # Newest first: restore, withdrawal, correction.
        self.assertLess(sheet.index("Karim3957"), sheet.index("Mona3957"))
        self.assertLess(sheet.index("Mona3957"), sheet.index("Lead"))
        # Markup escaped, reason kept as recorded.
        self.assertIn("=Lead &lt;3957&gt;", sheet)
        self.assertIn("=guideline &lt;3957&gt; clarified", sheet)
        self.assertNotIn("<3957>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, raw = day.get("/calibration/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [row["action"] for row in rows], ["restored", "withdrawn", "corrected"]
        )
        self.assertEqual(rows[0]["by"], "Karim3957")
        self.assertEqual(rows[2]["by"], "'=Lead <3957>")
        self.assertEqual(rows[2]["reason"], "'=guideline <3957> clarified")
        self.assertEqual(rows[2]["task"], "p-2")
        # One named batch with 3 decisions: median 3.00 by hand.
        self.assertEqual(
            [row["median_calibration_decisions_per_batch"] for row in rows],
            ["3.00"] * 3,
        )
        # Three named actors with one decision each: median 1.00.
        self.assertEqual(
            [row["median_all_calibration_decisions_per_actor"] for row in rows],
            ["1.00"] * 3,
        )
