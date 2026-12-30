"""Median rework-note decisions per actor across batches.

Hand-calculated first: Lead5285 edits a send-back note 3 times
across two batches, Dana5285 edits 2, Mona5285 edits 1, and one
edit has no actor recorded; named counts sorted 1/2/3, so the
median is 2.00 beside Decisions 7, on the printed register and
every CSV row. Adding Delta5285 with 4 edits makes counts
1/2/3/4 and the even median (2+3)/2 = 2.50 beside Decisions 11.
An empty register is undefined, never zero, and its CSV is the
header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_rework_note_decisions_print import (
    median_all_rework_note_decisions_per_actor,
)
from labelward.store import Store
from labelward.store_admin_types import ReworkNoteDecisionRow4038
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(actor: str) -> ReworkNoteDecisionRow4038:
    return {
        "batch_name": "Batch5285",
        "detail": "note edited",
        "actor": actor,
        "created_at": "2027-01-01T00:00:00+00:00",
    }


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllReworkNoteMedianActor5285Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def sent_back(self, batch_id: int, labeler_id: int) -> int:
        assignment = next(
            a
            for a in self.store.assignments_for_labeler(labeler_id)
            if a["batch_id"] == batch_id and a["external_id"] == "t-1"
        )
        self.store.submit(
            assignment["id"], [{"label": "positive", "bbox": None, "coord": None}]
        )
        self.store.request_rework(assignment["id"], "redo", "Lead5285")
        return int(assignment["id"])

    def test_median_per_actor_across_batches(self) -> None:
        status, sheet = self.day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median rework-note decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_rework_note_decisions_per_batch",
                    "median_all_rework_note_decisions_per_actor",
                ]
            ],
        )

        alpha = make_batch(self.store, "Alpha5285")
        beta = make_batch(self.store, "Beta5285")
        sara, _ = self.store.add_labeler("Sara5285")
        dana, _ = self.store.add_labeler("DanaLabeler5285")
        self.store.assign_batch(alpha, [sara["id"]], 0)
        self.store.assign_batch(beta, [dana["id"]], 0)
        task_a = self.sent_back(alpha, sara["id"])
        task_b = self.sent_back(beta, dana["id"])
        self.store.edit_rework_note(task_a, "redo one", "Lead5285")
        self.store.edit_rework_note(task_a, "redo two", "Lead5285")
        self.store.edit_rework_note(task_b, "redo three", "Lead5285")
        self.store.edit_rework_note(task_a, "redo four", "Dana5285")
        self.store.edit_rework_note(task_b, "redo five", "Dana5285")
        self.store.edit_rework_note(task_b, "redo six", "Mona5285")
        self.store.edit_rework_note(task_a, "redo seven")

        status, sheet = self.day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 7", sheet)
        self.assertIn(
            "Median rework-note decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 8)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 7)

        for note in ("redo eight", "redo nine", "redo ten", "redo eleven"):
            self.store.edit_rework_note(task_b, note, "Delta5285")
        status, sheet = self.day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 11", sheet)
        self.assertIn(
            "Median rework-note decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 12)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 11)

    def test_unrecorded_actor_outside(self) -> None:
        entries = [row("A")] * 3 + [row("B")] + [row("C")] * 2 + [row("")] * 5
        self.assertEqual(
            median_all_rework_note_decisions_per_actor(entries), Fraction(2)
        )
        self.assertIsNone(median_all_rework_note_decisions_per_actor([]))
        self.assertIsNone(median_all_rework_note_decisions_per_actor([row("  ")]))


if __name__ == "__main__":
    unittest.main()
