"""Printable calibration sheet: same report, clean page.

Hand-calculated first: six entries — CAL-A covers p-1 (consensus
positive), p-2 (consensus negative), p-3 (discussing); CAL-B covers
p-4 (discussing), p-5 (consensus positive), p-6 (consensus
negative), and p-6 is then withdrawn. Standing 5, consensus 3,
discussing 2, withdrawn 1, sessions 2, consensus share 3/5 =
60.00%, still discussing p-3 and p-4. The printed sheet carries
exactly those numbers, every entry with the withdrawn one named,
no form, and markup in a note escaped. An empty batch prints share
undefined, never 0; an archived batch prints named archived with
the same numbers.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv(
            "id,text\np-1,one\np-2,two\np-3,three\np-4,four\np-5,five\np-6,six\n",
            LABELS,
        )
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def add(
        self,
        external: str,
        outcome: str,
        ref: str,
        label: str = "",
        note: str = "",
    ) -> int:
        return int(
            self.store.add_calibration_entry(
                self.batch_id,
                ref,
                "2027-01-15",
                "=Mona",
                self.items[external],
                outcome,
                label or None,
                note or f"discussed {external} against the guideline",
                "QA lead",
            )
        )

    def test_print_sheet_matches_hand_calc(self) -> None:
        day, batch_id = self.day, self.batch_id
        # The Calibration screen links the printable sheet.
        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/calibration/print", page)

        self.add("p-1", "consensus", "CAL-A", label="positive")
        self.add("p-2", "consensus", "CAL-A", label="negative")
        self.add(
            "p-3",
            "discussing",
            "CAL-A",
            note="boundary <b>still</b> open",
        )
        self.add("p-4", "discussing", "CAL-B")
        self.add("p-5", "consensus", "CAL-B", label="positive")
        p6 = self.add("p-6", "consensus", "CAL-B", label="negative")
        self.store.withdraw_calibration_entry(batch_id, p6, "wrong session", "QA lead")

        status, sheet = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("Calibration sheet", sheet)
        self.assertIn("calibration-print-batch", sheet)
        self.assertIn("60.00%", sheet)
        self.assertIn("p-3", sheet)
        self.assertIn("p-4", sheet)
        self.assertIn("CAL-A", sheet)
        self.assertIn("CAL-B", sheet)
        self.assertIn("withdrawn", sheet)
        self.assertIn("boundary &lt;b&gt;still&lt;/b&gt; open", sheet)
        self.assertNotIn("<b>still</b>", sheet)
        for tag in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        # Same numbers in the CSV export, formula cell escaped.
        status, raw = day.get(f"/batch/{batch_id}/calibration.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0]["standing"], "5")
        self.assertEqual(rows[0]["consensus"], "3")
        self.assertEqual(rows[0]["discussing"], "2")
        self.assertEqual(rows[0]["percent_consensus"], "60.00")
        self.assertIn("'=Mona", raw)
        withdrawn = [r for r in rows if r["withdrawn"] == "yes"]
        self.assertEqual([r["external_id"] for r in withdrawn], ["p-6"])

        # Archived batch prints named archived, numbers unchanged.
        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("60.00%", sheet)

    def test_empty_and_unknown(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, sheet = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("Calibration sheet", sheet)
        self.assertIn("undefined", sheet)
        self.assertIn("No calibration recorded yet", sheet)
        self.assertNotIn("<form", sheet)

        status, _ = day.get("/batch/999999/calibration/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
