"""Printable rework queue decisions register and CSV.

Hand-calculated first: batch A t-1 disagreed and adjudicated, queued
to Omar open, corrected to done by Mona3979 with reason
"=final <3979> clarified"; t-2 queued to Sara open, withdrawn by
Karim3979 and restored by Dana3979; batch B's t-1 entry queued to
Omar open and withdrawn by Lina3979. The register is Decisions 4 =
corrected 1 + withdrawn 2 + restored 1, newest first, each row
naming the batch, the item and assignee as recorded now, the old
and new values, the reason, and who decided. Empty is Decisions 0
named, CSV header only. Markup is escaped and CSV formula cells
are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkQueueDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[int, dict[str, int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        for external, labels in (
            ("t-1", ("positive", "negative")),
            ("t-2", ("negative", "positive")),
        ):
            for labeler, label in zip((sara, omar), labels, strict=True):
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (items[external], labeler["id"]),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": label}])
            self.store.adjudicate(
                items[external],
                [{"label": labels[0]}],
                "lead decision",
                "QA lead",
            )
        return batch_id, items

    def queue(self, batch_id: int, item_id: int, assignee: str) -> int:
        return int(
            self.store.add_rework_queue_item(
                batch_id,
                item_id,
                assignee,
                "2027-01-15",
                "redo against the final",
                "open",
                "QA lead",
            )
        )

    def test_register_counts_newest_first_and_csv(self) -> None:
        store, day = self.store, self.day
        status, sheet = day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework queue decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No rework queue decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        status, raw = day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, items_a = self.batch("rework-a3979")
        omar_entry = self.queue(batch_a, items_a["t-1"], "Omar")
        store.correct_rework_queue_item(
            batch_a,
            omar_entry,
            items_a["t-1"],
            "Omar",
            "2027-01-15",
            "redo against the final",
            "done",
            "=final <3979> clarified",
            "Mona3979",
            done_date="2027-01-16",
            done_by="Omar",
            done_note="redone and checked",
        )
        sara_entry = self.queue(batch_a, items_a["t-2"], "Sara")
        store.withdraw_rework_queue_item(
            batch_a, sara_entry, "queued twice", "Karim3979"
        )
        store.restore_rework_queue_item(
            batch_a, sara_entry, "still needs redo", "Dana3979"
        )
        batch_b, items_b = self.batch("rework-b3979")
        other = self.queue(batch_b, items_b["t-1"], "Omar")
        store.withdraw_rework_queue_item(batch_b, other, "entry dropped", "Lina3979")

        status, screen = day.get(f"/batch/{batch_a}/rework-queue")
        self.assertEqual(status, 200)
        self.assertIn("/rework-queue/decisions/print", screen)
        self.assertIn("/rework-queue/decisions.csv", screen)

        status, sheet = day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("rework-a3979", sheet)
        self.assertIn("rework-b3979", sheet)
        self.assertIn("/ Omar / open -&gt;", sheet)
        self.assertIn("/ Omar / done", sheet)
        self.assertIn("=final &lt;3979&gt; clarified", sheet)
        self.assertNotIn("<3979>", sheet)
        self.assertNotIn("<form", sheet)
        # Newest first: Lina3979, Dana3979, Karim3979, Mona3979.
        positions = [
            sheet.index(name)
            for name in ("Lina3979", "Dana3979", "Karim3979", "Mona3979")
        ]
        self.assertEqual(positions, sorted(positions))

        status, raw = day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "item",
                "assignee",
                "old_value",
                "new_value",
                "reason",
                "by",
                "when",
                "median_rework_queue_decisions_per_batch",
                "median_all_rework_queue_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Batch A 3 decisions, batch B 1: sorted 1/3, median 2.00.
        self.assertEqual([r[9] for r in rows[1:]], ["2.00"] * 4)
        # Four named actors, one decision each: median 1.00.
        self.assertEqual([r[10] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["withdrawn", "restored", "withdrawn", "corrected"],
        )
        self.assertEqual(rows[4][2], "t-1")
        self.assertEqual(rows[4][3], "Omar")
        self.assertTrue(rows[4][4].endswith("/ Omar / open"))
        self.assertTrue(rows[4][5].endswith("/ Omar / done"))
        self.assertEqual(rows[4][6], "'=final <3979> clarified")
        self.assertEqual(rows[1][7], "Lina3979")


if __name__ == "__main__":
    unittest.main()
