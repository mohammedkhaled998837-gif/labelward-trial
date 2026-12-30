"""Median rework queue decisions per batch beside register.

Hand first: Alpha5131 3 recorded rework queue decisions,
Beta5131 1, Gamma5131 2, quiet batch none outside; sorted
1/2/3 median 2.00 beside Decisions 6. Delta5131 4 makes
sorted 1/2/3/4 median 2.50 beside Decisions 10. Empty
undefined, CSV header only with new last column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.rework_queue_decisions_print import (
    median_rework_queue_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkQueueMedian5131Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if decisions == 0:
            return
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
        entry = int(
            self.store.add_rework_queue_item(
                batch_id,
                items["t-1"],
                "Omar",
                "2027-01-15",
                "redo against the final",
                "open",
                "QA lead",
            )
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_rework_queue_item(
                    batch_id, entry, "queued twice", "Mona5131"
                )
            else:
                self.store.restore_rework_queue_item(
                    batch_id, entry, "still needs redo", "Karim5131"
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_rework_queue_decisions_per_batch([]))
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median rework queue decisions per batch: undefined", sheet)
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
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
                ]
            ],
        )

        self.batch("Alpha5131", 3)
        self.batch("Beta5131", 1)
        self.batch("Gamma5131", 2)
        self.batch("Quiet5131", 0)
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median rework queue decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[9] for row in rows[1:]], ["2.00"] * 6)
        # Mona5131 4 decisions, Karim5131 2: sorted 2/4, median 3.00.
        self.assertEqual([row[10] for row in rows[1:]], ["3.00"] * 6)

        self.batch("Delta5131", 4)
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median rework queue decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[9] for row in rows[1:]], ["2.50"] * 10)
        # Mona5131 6 decisions, Karim5131 4: sorted 4/6, median 5.00.
        self.assertEqual([row[10] for row in rows[1:]], ["5.00"] * 10)


if __name__ == "__main__":
    unittest.main()
