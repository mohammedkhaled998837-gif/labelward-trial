"""Printable item-note decisions register and CSV.

Hand-calculated first: Sara writes one note, the lead answers it,
Mona reopens it, Karim withdraws it, Dana restores it. That is
Decisions 5 = written 1 + answered 1 + reopened 1 + withdrawn 1 +
restored 1, newest first, and the answer text stays on record
after the reopen clears it from the note. Empty register is
Decisions 0 named, CSV header only. The sheet has no form.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemNoteDecisionsPrint3950Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "notes3950", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)

    def tearDown(self) -> None:
        self.day.close()

    def test_decisions_register_hand_calc(self) -> None:
        day, store = self.day, self.store
        status, sheet = day.get("/item-notes/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No item note has been written", sheet)
        status, raw, _ = day.request("GET", "/item-notes/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.decode().strip().splitlines()), 1)

        note = store.add_item_note(
            self.batch_id, "t-1", "Sara", "question", "=sarcasm <3950>?"
        )
        store.answer_item_note(note, "=intent <3950>", "=Lead <3950>")
        store.reopen_item_note(note, "=wrong <3950> call", "Mona3950")
        store.withdraw_item_note(note, "duplicate", "Karim3950")
        store.restore_item_note(note, "still needed", "Dana3950")

        status, sheet = day.get("/item-notes/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 5", sheet)
        self.assertIn("written 1", sheet)
        self.assertIn("answered 1", sheet)
        self.assertIn("reopened 1", sheet)
        self.assertIn("withdrawn 1", sheet)
        self.assertIn("restored 1", sheet)
        # Answer survives the reopen in the register, escaped.
        self.assertIn("=intent &lt;3950&gt;", sheet)
        self.assertIn("=sarcasm &lt;3950&gt;?", sheet)
        self.assertIn("=Lead &lt;3950&gt;", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name) for name in ("Dana3950", "Karim3950", "Mona3950", "Sara")
        ]
        self.assertEqual(order, sorted(order))

        status, raw, _ = day.request("GET", "/item-notes/decisions.csv")
        self.assertEqual(status, 200)
        lines = raw.decode().strip().splitlines()
        self.assertEqual(len(lines), 6)
        # Five actors, one decision each: median 1.00 by hand.
        self.assertTrue(
            lines[0].endswith(",median_item_note_decisions_per_actor"), lines[0]
        )
        self.assertEqual([line.rsplit(",", 1)[-1] for line in lines[1:]], ["1.00"] * 5)
        self.assertIn("'=Lead <3950>", raw.decode())
        self.assertIn("'=wrong <3950> call", raw.decode())

        status, page = day.get("/item-notes")
        self.assertEqual(status, 200)
        self.assertIn("/item-notes/decisions/print", page)
        self.assertIn("/item-notes/decisions.csv", page)


if __name__ == "__main__":
    unittest.main()
