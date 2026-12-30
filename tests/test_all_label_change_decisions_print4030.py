"""Printable all-batch label-change decisions register and CSV.

Hand-calculated first: batch Alpha4030 (positive/negative): add
"=extra <4030>" by "=Lead <4030>", rename negative to
neutral4030 by Mona4030, remove "=extra <4030>" by Karim4030.
Batch Beta4030: add maybe4030 by Dana4030. The register is
Decisions 4 = Added 2 + Renamed 1 + Removed 1, newest first
Dana/Karim/Mona/Lead, each row naming the batch as recorded now,
the recorded detail, and who decided. Empty is Decisions 0 named,
CSV header only. Markup is escaped and CSV formula cells are
escaped. Medians by hand from these rows: per batch Alpha 3 and
Beta 1, sorted 1, 3, middle two (1 + 3) / 2 = 2.00; per actor
Lead, Mona, Karim and Dana 1 each, sorted 1, 1, 1, 1, middle
two (1 + 1) / 2 = 1.00.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllLabelChangeDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable label-change decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No label-change decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a = self.batch("Alpha4030")
        batch_b = self.batch("Beta4030")
        self.store.add_label(batch_a, "=extra <4030>", "=Lead <4030>")
        self.store.rename_label(batch_a, "negative", "neutral4030", "Mona4030")
        self.store.remove_label(batch_a, "=extra <4030>", "Karim4030")
        self.store.add_label(batch_b, "maybe4030", "Dana4030")

        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Added 2", sheet)
        self.assertIn("Renamed 1", sheet)
        self.assertIn("Removed 1", sheet)
        # Hand: batches 3 and 1 -> (1 + 3) / 2 = 2.00; four
        # actors at 1 each -> (1 + 1) / 2 = 1.00.
        self.assertIn("Median label-change decisions per batch: 2.00", sheet)
        self.assertIn(
            "Median label-change decisions per actor across batches: 1.00", sheet
        )
        self.assertIn("Alpha4030", sheet)
        self.assertIn("Beta4030", sheet)
        self.assertIn("=Lead &lt;4030&gt;", sheet)
        self.assertNotIn("=Lead <4030>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [
            sheet.index(name) for name in ("Dana4030", "Karim4030", "Mona4030", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/label-change-decisions/print", page)
        self.assertIn("/label-change-decisions.csv", page)

        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "detail",
                "by",
                "when",
                "median_label_change_decisions_per_batch",
                "median_all_label_change_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Hand: (1 + 3) / 2 = 2.00 per batch, (1 + 1) / 2 = 1.00
        # per actor, on every row.
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["added", "removed", "renamed", "added"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4030", "Karim4030", "Mona4030", "'=Lead <4030>"],
        )
        self.assertEqual(rows[1][1], "Beta4030")
        self.assertEqual(rows[4][2], "'=extra <4030>")


if __name__ == "__main__":
    unittest.main()
