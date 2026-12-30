"""Printable quality-bar register for one batch.

Hand-calculated first: batch "=Batch <3747>" gets bar 80 set by
"=Lead <3747>", then 87.5 by "Lead2-3747", then cleared by
"Lead3-3747", then 90 by "=Lead <3747>". Current bar is 90.00% set
by "=Lead <3747>"; changes 4 = set 3 + cleared 1, newest first
set 90, cleared, set 87.5, set 80. Markup escaped on the sheet,
CSV formula cells escaped, CSV header + current row + 4 change
rows. A batch with no bar names none set and changes 0; its CSV
is header + current row. Unknown batch 404 on both.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class QualityBarPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-0,first\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_no_bar_named_and_unknown_404(self) -> None:
        batch_id = self._batch("empty3747")
        status, sheet = self.day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality bar", sheet)
        self.assertIn("none set", sheet)
        self.assertIn("Changes 0", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            rows[0],
            [
                "row_type",
                "detail",
                "actor",
                "created_at",
                "median_quality_bar_decisions_per_actor",
            ],
        )
        self.assertEqual(rows[1][0], "current")
        self.assertEqual(rows[1][4], "undefined")
        for path in (
            "/batch/999999/quality-bar/print",
            "/batch/999999/quality-bar.csv",
        ):
            status, _ = self.day.get(path)
            self.assertEqual(status, 404, path)

    def test_bar_register_print_and_csv(self) -> None:
        batch_id = self._batch("=Batch <3747>")
        self.store.set_quality_bar(batch_id, 80, "=Lead <3747>")
        self.store.set_quality_bar(batch_id, 87.5, "Lead2-3747")
        self.store.clear_quality_bar(batch_id, "Lead3-3747")
        self.store.set_quality_bar(batch_id, 90, "=Lead <3747>")

        status, screen = self.day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/quality-bar/print", screen)
        self.assertIn("90.00% match with the final label", screen)

        status, sheet = self.day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality bar", sheet)
        self.assertIn("=Batch &lt;3747&gt;", sheet)
        self.assertIn("Current bar: 90.00%", sheet)
        self.assertIn("Changes 4", sheet)
        self.assertIn("Set 3", sheet)
        self.assertIn("Cleared 1", sheet)
        self.assertIn("=Lead &lt;3747&gt;", sheet)
        self.assertNotIn("<3747>", sheet)
        newest = sheet.index("match-with-final bar 90.00%")
        cleared = sheet.index("quality_bar_cleared")
        middle = sheet.index("match-with-final bar 87.50%")
        oldest = sheet.index("match-with-final bar 80.00%")
        self.assertLess(newest, cleared)
        self.assertLess(cleared, middle)
        self.assertLess(middle, oldest)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[1][0], "current")
        self.assertIn("90.00%", rows[1][1])
        self.assertEqual(rows[1][2], "'=Lead <3747>")
        self.assertEqual(
            [row[0] for row in rows[2:]],
            [
                "quality_bar_set",
                "quality_bar_cleared",
                "quality_bar_set",
                "quality_bar_set",
            ],
        )
        self.assertIn("87.50%", rows[4][1])
        # By hand: =Lead <3747> 2 decisions, Lead2-3747 1,
        # Lead3-3747 1; counts 2/1/1 sorted 1/1/2, median 1.00
        # on the current row and every change row.
        self.assertEqual(
            rows[0],
            [
                "row_type",
                "detail",
                "actor",
                "created_at",
                "median_quality_bar_decisions_per_actor",
            ],
        )
        self.assertEqual([row[4] for row in rows[1:]], ["1.00"] * 5)


if __name__ == "__main__":
    unittest.main()
