"""Median rework queue decisions per actor across batches.

Hand first: Lead5341 recorded 3 decisions across batches,
Dana5341 2, Mona5341 1; sorted 1/2/3 median 2.00 beside
Decisions 6. Delta5341 with 4 makes sorted 1/2/3/4 median
2.50 beside Decisions 10. Empty undefined, CSV header only
with the new last column.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.rework_queue_decisions_print import (
    median_all_rework_queue_decisions_per_actor,
)
from labelward.store_rework_queue import ReworkDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(actor: str) -> ReworkDecisionRow:
    return {
        "batch_name": "Alpha5341",
        "item": "t-1",
        "assignee": "Omar",
        "old_value": "",
        "new_value": "",
        "reason": "redo",
        "actor": actor,
        "created_at": "2027-01-15",
    }


class AllReworkQueueMedian5341Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, actors: list[str]) -> None:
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
            row_["external_id"]: row_["id"] for row_ in self.store.list_items(batch_id)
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
        for step, actor in enumerate(actors):
            if step % 2 == 0:
                self.store.withdraw_rework_queue_item(
                    batch_id, entry, "queued twice", actor
                )
            else:
                self.store.restore_rework_queue_item(
                    batch_id, entry, "still needs redo", actor
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_all_rework_queue_decisions_per_actor([]))
        entries = (
            [row("A5341")] * 7
            + [row("B5341")]
            + [row("C5341")] * 7
            + [row("D5341")] * 12
            + [row(""), row("  ")]
        )
        self.assertEqual(
            median_all_rework_queue_decisions_per_actor(entries),
            Fraction(7),
        )
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median rework queue decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 11)
        self.assertEqual(rows[0][-1], "median_all_rework_queue_decisions_per_actor")

        self.batch("Alpha5341", ["Lead5341", "Dana5341", "Mona5341"])
        self.batch("Beta5341", ["Lead5341", "Dana5341"])
        self.batch("Gamma5341", ["Lead5341"])
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median rework queue decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self.batch("Delta5341", ["Delta5341"] * 4)
        status, sheet = self.day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median rework queue decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
