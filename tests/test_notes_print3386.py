"""Printable item questions sheet: same report, clean page.

Hand-calculated first: five notes — Sara questions t-1, Omar flags
t-1, Sara questions t-2, Omar flags t-3, Sara flags t-3. Answering
two and withdrawing one open note leaves standing 4, open 2,
answered 2, answered percent 2/4 = 50.00%, withdrawn 1 named and
outside the counts. The printed sheet carries exactly those numbers,
every note with its state and answer, no form, and markup in a note
escaped. An empty sheet prints percent undefined, never 0.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class NotesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc(self) -> None:
        day, store, batch_id = self.day, self.store, self.batch_id
        # The Item questions screen links the printable sheet.
        status, page = day.get("/item-notes")
        self.assertEqual(status, 200)
        self.assertIn("/item-notes/print", page)

        first = store.add_item_note(
            batch_id, "t-1", "Sara", "question", "Is sarcasm positive here?"
        )
        second = store.add_item_note(
            batch_id, "t-1", "Omar", "flag", "Text looks truncated"
        )
        third = store.add_item_note(
            batch_id, "t-2", "Sara", "question", "Which label for a question?"
        )
        store.add_item_note(batch_id, "t-3", "Omar", "flag", "=formula in text")
        store.add_item_note(
            batch_id, "t-3", "Sara", "flag", "<b>markup</b> in the note"
        )
        store.answer_item_note(first, "Yes, label the intent", "QA lead")
        store.answer_item_note(second, "Source file checked, keep it", "QA lead")
        store.withdraw_item_note(third, "guideline now covers it", "Sara")

        report = store.item_notes()
        self.assertEqual((report["open_count"], report["answered_count"]), (2, 2))
        self.assertEqual(report["answered_percent"], "50.00")

        status, printed = day.get("/item-notes/print")
        self.assertEqual(status, 200)
        self.assertIn("50.00%", printed)
        self.assertIn("Is sarcasm positive here?", printed)
        self.assertIn("Yes, label the intent", printed)
        self.assertIn("withdrawn", printed)
        self.assertIn("guideline now covers it", printed)
        self.assertIn("&lt;b&gt;markup&lt;/b&gt;", printed)
        self.assertNotIn("<b>markup</b>", printed)
        self.assertNotIn("<form", printed)
        self.assertNotIn("<input", printed)
        self.assertNotIn("<button", printed)
        self.assertNotIn("<select", printed)
        self.assertIn("@media print", printed)
        self.assertIn("Prepared by", printed)
        self.assertIn("Reviewed by", printed)

        # The CSV export carries the same notes, formula escaped.
        status, csv_text = day.get("/item-notes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(len(rows), 6)
        self.assertIn("'=formula in text", csv_text)

    def test_empty_sheet_percent_undefined(self) -> None:
        status, printed = self.day.get("/item-notes/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", printed)
        self.assertNotIn("<form", printed)


if __name__ == "__main__":
    unittest.main()
