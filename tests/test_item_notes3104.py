"""Labeler question/flag on an item, leader answer.

Hand-calculated first: four notes on assigned items, none answered
is open 4, answered 0, 0.00%. Answering one is open 3, answered 1,
25.00%. Answering a second then reopening it returns to 25.00%.
Withdrawing one open note leaves standing 3 with 1 answered =
33.33%; restoring returns 25.00%. No standing notes means the
percent is undefined, never 0. A note from a labeler not assigned
to the item, an unknown kind, a blank text, and the same standing
note twice are refused by name and nothing is saved.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemNotesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("Mona")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)

    def tearDown(self) -> None:
        self.day.close()

    def test_question_flag_answer_week(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.item_notes(batch_id)
        self.assertEqual((empty["open_count"], empty["answered_count"]), (0, 0))
        self.assertIsNone(empty["answered_percent"])

        first = store.add_item_note(
            batch_id, "t-1", "Sara", "question", "Is sarcasm positive here?"
        )
        second = store.add_item_note(
            batch_id, "t-1", "Omar", "flag", "Text looks truncated"
        )
        third = store.add_item_note(
            batch_id, "t-2", "Sara", "question", "Which label for a question?"
        )
        store.add_item_note(batch_id, "t-3", "Omar", "flag", "=formula in the text")
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (4, 0))
        self.assertEqual(report["answered_percent"], "0.00")

        with self.assertRaises(StoreError):
            store.add_item_note(batch_id, "t-1", "Mona", "question", "not assigned")
        with self.assertRaises(StoreError):
            store.add_item_note(batch_id, "t-1", "Sara", "note", "unknown kind")
        with self.assertRaises(StoreError):
            store.add_item_note(batch_id, "t-1", "Sara", "question", "  ")
        with self.assertRaises(StoreError):
            store.add_item_note(
                batch_id, "t-1", "sara", "question", "is sarcasm positive here?"
            )
        with self.assertRaises(StoreError):
            store.add_item_note(batch_id, "t-99", "Sara", "question", "no such item")
        self.assertEqual(store.item_notes(batch_id)["open_count"], 4)

        store.answer_item_note(first, "Yes, label the intent", "QA lead")
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (3, 1))
        self.assertEqual(report["answered_percent"], "25.00")
        with self.assertRaises(StoreError):
            store.answer_item_note(first, "again", "QA lead")
        with self.assertRaises(StoreError):
            store.answer_item_note(second, "  ", "QA lead")

        store.answer_item_note(second, "Source file checked, keep it", "QA lead")
        self.assertEqual(store.item_notes(batch_id)["answered_percent"], "50.00")
        store.reopen_item_note(second, "source was re-sent", "Omar")
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (3, 1))
        self.assertEqual(report["answered_percent"], "25.00")

        store.withdraw_item_note(third, "asked twice", "Sara")
        report = store.item_notes(batch_id)
        self.assertEqual((report["open_count"], report["answered_count"]), (2, 1))
        self.assertEqual(report["answered_percent"], "33.33")
        with self.assertRaises(StoreError):
            store.answer_item_note(third, "late answer", "QA lead")
        store.restore_item_note(third, "still needs an answer", "QA lead")
        self.assertEqual(store.item_notes(batch_id)["answered_percent"], "25.00")

        status, page = day.get("/item-notes")
        self.assertEqual(status, 200)
        self.assertIn("Is sarcasm positive here?", page)
        self.assertIn("Yes, label the intent", page)
        self.assertIn("25.00% answered", page)
        status, csv_text = day.get("/item-notes.csv")
        self.assertEqual(status, 200)
        self.assertIn("'=formula in the text", csv_text)
        self.assertEqual(csv_text.count("\n"), 5)

        status, _, location = day.post_form(
            "/item-notes",
            {
                "batch_id": str(batch_id),
                "external_id": "t-2",
                "labeler_name": "Omar",
                "kind": "question",
                "note_text": "Posted from the screen?",
            },
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.assertEqual(store.item_notes(batch_id)["open_count"], 4)


if __name__ == "__main__":
    unittest.main()
