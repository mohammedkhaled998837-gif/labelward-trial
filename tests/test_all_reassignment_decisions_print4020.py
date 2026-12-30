"""Printable all-batch reassignment decisions register and CSV.

Hand-calculated first: batch Alpha4020 t-1 reassigned
Sara-Alpha4020 -> Mona-Alpha4020 by "=Lead <4020>", t-2 removed
from Omar-Alpha4020 with no actor recorded; batch Beta4020 t-1
reassigned Sara-Beta4020 -> Mona-Beta4020 by Dana4020. The
register is Decisions 3 = Reassigned 2 + Removed 1, newest first
Dana4020 / not recorded / Lead, each row naming the batch as
recorded now, the recorded detail, and who decided. Empty is
Decisions 0 named, CSV header only. Markup is escaped and CSV
formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllReassignmentDecisionsPrintTest4020(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[int, dict[str, int], int]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        mona, _ = self.store.add_labeler(f"Mona-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        assignments: dict[str, int] = {}
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            assignments[external] = int(assignment["id"])
        return batch_id, assignments, int(mona["id"])

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable reassignment decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No reassignment decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/reassignment-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, assignments_a, mona_a = self.batch("Alpha4020")
        _, assignments_b, mona_b = self.batch("Beta4020")
        self.store.reassign_assignment(assignments_a["t-1"], mona_a, "=Lead <4020>")
        self.assertTrue(self.store.remove_assignment(assignments_a["t-2"]))
        self.store.reassign_assignment(assignments_b["t-1"], mona_b, "Dana4020")

        status, sheet = self.day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Reassigned 2", sheet)
        self.assertIn("Removed 1", sheet)
        self.assertIn("Alpha4020", sheet)
        self.assertIn("Beta4020", sheet)
        self.assertIn("=Lead &lt;4020&gt;", sheet)
        self.assertNotIn("=Lead <4020>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [sheet.index(name) for name in ("Dana4020", "not recorded", "Lead")]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/reassignment-decisions/print", page)
        self.assertIn("/reassignment-decisions.csv", page)

        status, raw = self.day.get("/reassignment-decisions.csv")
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
                "median_reassignment_decisions_per_batch",
                "median_all_reassignment_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual([row[5] for row in rows[1:]], ["1.50"] * 3)
        # Two named actors, one decision each by hand, and the
        # removal records no actor: median 1.00.
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["reassigned", "removed", "reassigned"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4020", "not recorded", "'=Lead <4020>"],
        )
        self.assertEqual(
            rows[3][2],
            "task t-1: Sara-Alpha4020 -> Mona-Alpha4020",
        )
        self.assertEqual(
            rows[2][2],
            "task t-2 unassigned from Omar-Alpha4020",
        )


if __name__ == "__main__":
    unittest.main()
