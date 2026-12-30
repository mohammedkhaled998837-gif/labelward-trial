"""Median item-note decisions per actor beside the register.

Hand first: Alpha5096 3 recorded item-note decisions, Beta5096
1, Gamma5096 2; sorted 1/2/3 median 2.00 beside Decisions 6.
Delta5096 4 makes sorted 1/2/3/4 median 2.50 beside
Decisions 10. Empty undefined, CSV header only with new last
column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.item_note_decisions_print import (
    median_item_note_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemNoteMedian5096Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes5096", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        ids = []
        for name in ("Alpha5096", "Beta5096", "Gamma5096", "Delta5096"):
            labeler, _ = self.store.add_labeler(name)
            ids.append(labeler["id"])
        self.store.assign_batch(batch_id, ids, 4)

    def tearDown(self) -> None:
        self.day.close()

    def actor(self, name: str, decisions: int) -> None:
        task = next(
            row["external_id"]
            for row in self.store.assignments_for_batch(self.batch_id)
            if row["labeler_name"] == name
        )
        note = self.store.add_item_note(
            self.batch_id, task, name, "question", f"note by {name}"
        )
        for step in range(1, decisions):
            if step % 2 == 1:
                self.store.withdraw_item_note(note, "duplicate", name)
            else:
                self.store.restore_item_note(note, "still needed", name)

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_item_note_decisions_per_actor([]))
        status, sheet = self.day.get("/item-notes/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median item-note decisions per actor: undefined", sheet)
        status, raw = self.day.get("/item-notes/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_item_note_decisions_per_actor",
                ]
            ],
        )

        self.actor("Alpha5096", 3)
        self.actor("Beta5096", 1)
        self.actor("Gamma5096", 2)
        status, sheet = self.day.get("/item-notes/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median item-note decisions per actor: 2.00", sheet)
        status, raw = self.day.get("/item-notes/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        self.actor("Delta5096", 4)
        status, sheet = self.day.get("/item-notes/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median item-note decisions per actor: 2.50", sheet)
        status, raw = self.day.get("/item-notes/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
