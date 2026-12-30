"""Median rework note edits per actor beside the batch register.

Hand-calculated first: Alpha5223 edits the note 3 times,
Beta5223 once and Gamma5223 twice in the same batch, and one
edit has no recorded actor and stays outside the median.
Counts sorted 1/2/3, so the median is 2.00 beside Rework note
edits 7, on the printed register and every CSV row. Adding
Delta5223 with 4 edits makes counts 1/2/3/4 and the even
median (2+3)/2 = 2.50 beside Rework note edits 11. A batch
with no edited note is undefined, never 0, CSV header only
with the median column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.rework_note_edits_print import (
    median_rework_note_edits_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ReworkNoteEditsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Rework edits median main")
        self.empty = make_batch(self.day, "Rework edits median empty")
        sara, _ = self.store.add_labeler("Sara5223")
        self.store.assign_batch(self.main, [sara["id"]], 0)
        assignment = self.store.assignments_for_labeler(sara["id"])[0]
        self.assignment_id = assignment["id"]
        self.store.submit(
            self.assignment_id, [{"label": "positive", "bbox": None, "coord": None}]
        )
        self.store.request_rework(self.assignment_id, "fix tone", "Lead5223")
        self.edit_number = 0

    def tearDown(self) -> None:
        self.day.close()

    def _edit(self, actor: str | None, count: int) -> None:
        for _ in range(count):
            self.edit_number += 1
            self.store.edit_rework_note(
                self.assignment_id,
                f"fix tone, wording {self.edit_number}",
                actor,
            )

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/rework-note-edits.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Median rework note edits per actor: undefined", sheet)
        rows = self._csv_rows(self.empty)
        self.assertEqual(
            rows,
            [["detail", "edited_by", "when", "median_rework_note_edits_per_actor"]],
        )
        self.assertIsNone(median_rework_note_edits_per_actor([]))

    def test_median_beside_register(self) -> None:
        self._edit("Alpha5223", 3)
        self._edit("Beta5223", 1)
        self._edit("Gamma5223", 2)
        self._edit(None, 1)

        status, sheet = self.day.get(f"/batch/{self.main}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Rework note edits 7", sheet)
        self.assertIn("Median rework note edits per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(
            rows[0],
            ["detail", "edited_by", "when", "median_rework_note_edits_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 7)

        self._edit("Delta5223", 4)
        status, sheet = self.day.get(f"/batch/{self.main}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Rework note edits 11", sheet)
        self.assertIn("Median rework note edits per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 11)

        events = [
            event
            for event in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if event["kind"] == "rework_note_edited"
        ]
        self.assertEqual(median_rework_note_edits_per_actor(events), Fraction(5, 2))


if __name__ == "__main__":
    unittest.main()
