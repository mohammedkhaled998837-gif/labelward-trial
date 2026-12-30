"""Median answer time for item questions and flags.

Hand-calculated first: standing answered notes answered 1, 3, and
10 hours after they were written have median answer time 3.00
hours, beside an answered share of 3/4 = 75.00% with one note
still open; a withdrawn note answered after 100 hours stays
outside. Adding a standing answer after 4 hours makes the
durations 1, 3, 4, 10, so the median is (3 + 4) / 2 = 3.50 hours
beside 4/5 = 80.00%. Reopening that note returns the median to
3.00 beside 3/5 = 60.00%. No standing answered note means the
median is undefined, never 0.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
CREATED = "2027-01-10T00:00:00Z"


class ItemNoteMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes-median-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)

    def tearDown(self) -> None:
        self.day.close()

    def _answered_after(self, note_id: int, answered_at: str) -> None:
        self.store.answer_item_note(note_id, "Answered", "QA lead")
        self.store.db.execute(
            "UPDATE item_notes SET created_at = ?, answered_at = ? WHERE id = ?",
            (CREATED, answered_at, note_id),
        )
        self.store.db.commit()

    def test_median_answer_hours_matches_hand_calc(self) -> None:
        day, store, batch_id = self.day, self.store, self.batch_id
        self.assertIsNone(store.item_notes(batch_id)["median_answer_hours"])

        first = store.add_item_note(batch_id, "t-1", "Sara", "question", "One?")
        second = store.add_item_note(batch_id, "t-1", "Omar", "flag", "Two?")
        third = store.add_item_note(batch_id, "t-2", "Sara", "question", "Three?")
        store.add_item_note(batch_id, "t-2", "Omar", "question", "Still open?")
        withdrawn = store.add_item_note(batch_id, "t-3", "Sara", "flag", "Gone?")
        self._answered_after(first, "2027-01-10T01:00:00Z")
        self._answered_after(second, "2027-01-10T03:00:00Z")
        self._answered_after(third, "2027-01-10T10:00:00Z")
        self._answered_after(withdrawn, "2027-01-14T04:00:00Z")
        store.withdraw_item_note(withdrawn, "asked twice", "Sara")

        report = store.item_notes(batch_id)
        self.assertEqual(report["answered_percent"], "75.00")
        self.assertEqual(report["median_answer_hours"], "3.00")

        status, page = day.get("/item-notes")
        self.assertEqual(status, 200)
        self.assertIn("75.00% answered", page)
        self.assertIn("median answer time 3.00 hours", page)
        status, printed = day.get("/item-notes/print")
        self.assertEqual(status, 200)
        self.assertIn("Median answer hours", printed)
        self.assertIn("3.00", printed)
        status, csv_text = day.get("/item-notes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertEqual(len(rows), 5)
        self.assertEqual({row["median_answer_hours"] for row in rows}, {"3.00"})

        fourth = store.add_item_note(batch_id, "t-3", "Omar", "question", "Four?")
        self._answered_after(fourth, "2027-01-10T04:00:00Z")
        report = store.item_notes(batch_id)
        self.assertEqual(report["answered_percent"], "80.00")
        self.assertEqual(report["median_answer_hours"], "3.50")

        store.reopen_item_note(fourth, "answer needs another look", "Omar")
        report = store.item_notes(batch_id)
        self.assertEqual(report["answered_percent"], "60.00")
        self.assertEqual(report["median_answer_hours"], "3.00")


if __name__ == "__main__":
    unittest.main()
