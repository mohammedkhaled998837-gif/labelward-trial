"""Printable all-batch withdrawn-label decisions register and CSV.

Hand-calculated first: batch Alpha4014 t-1 and t-2 submitted by
"=Sara <4014>", t-1 withdrawn by "=Lead <4014>", t-2 withdrawn by
Mona4014; batch Beta4014 t-1 submitted by Dana4014, withdrawn with
no actor recorded. The register is Decisions 3, newest first:
Beta t-1 (not recorded), Alpha t-2 (Mona4014), Alpha t-1
(=Lead <4014>), each row naming the batch as recorded now, the
recorded detail, and who withdrew. Empty is Decisions 0 named,
CSV header only. Markup is escaped and CSV formula cells are
escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllWithdrawnLabelDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, labeler_name: str) -> tuple[int, dict[str, int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labeler, _ = self.store.add_labeler(labeler_name)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        assignments = {
            row["external_id"]: row["id"]
            for row in self.store.assignments_for_labeler(labeler["id"])
            if row["batch_id"] == batch_id
        }
        for assignment_id in assignments.values():
            self.store.submit(assignment_id, [{"label": "positive"}])
        return batch_id, assignments

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable withdrawn-label decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No label withdrawal has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, assignments_a = self.batch("Alpha4014", "=Sara <4014>")
        _, assignments_b = self.batch("Beta4014", "Dana4014")
        self.assertTrue(self.store.withdraw_label(assignments_a["t-1"], "=Lead <4014>"))
        self.assertTrue(self.store.withdraw_label(assignments_a["t-2"], "Mona4014"))
        self.assertTrue(self.store.withdraw_label(assignments_b["t-1"]))

        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Alpha4014", sheet)
        self.assertIn("Beta4014", sheet)
        self.assertIn("task t-1 withdrawn by =Sara &lt;4014&gt;", sheet)
        self.assertIn("=Lead &lt;4014&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertNotIn("=Lead <4014>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [sheet.index(name) for name in ("Dana4014", "Mona4014", "Lead")]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/withdrawn-label-decisions/print", page)
        self.assertIn("/withdrawn-label-decisions.csv", page)

        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "detail",
                "by",
                "when",
                "median_withdrawn_label_decisions_per_batch",
                "median_all_withdrawn_label_decisions_per_actor",
            ],
        )
        self.assertEqual([row[4] for row in rows[1:]], ["1.50"] * 3)
        self.assertEqual([row[5] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4014", "Alpha4014", "Alpha4014"],
        )
        self.assertEqual(
            [row[2] for row in rows[1:]],
            ["not recorded", "Mona4014", "'=Lead <4014>"],
        )
        self.assertEqual(
            rows[3][1],
            "task t-1 withdrawn by =Sara <4014>; answer kept in history",
        )


if __name__ == "__main__":
    unittest.main()
