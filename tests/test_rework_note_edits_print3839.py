"""Printable rework note edits register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar,
5 assignments (Sara t-1/t-2/t-4 primary, Omar t-1 overlap and
t-3 primary). Sara submits t-1 positive and Omar submits t-3
negative. Both are sent back: Sara's note "=fix <3839> tone",
Omar's "check spelling". Editing Sara's note to "fix tone and
spelling" by =Lead <3839>, then Omar's to "=check <3839> names"
with no actor, leaves Rework note edits 2, newest first: t-3
'check spelling' -> '=check <3839> names' (actor not recorded)
before t-1 '=fix <3839> tone' -> 'fix tone and spelling' (actor
=Lead <3839>). The companion batch edited nothing: 0 named empty,
CSV header only. Both read the same list_events rows as the batch
screen's event log, filtered to rework_note_edited.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ReworkNoteEditsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Rework notes main")
        self.companion = make_batch(self.store, "Rework notes companion")
        sara, _ = self.store.add_labeler("Sara3839")
        omar, _ = self.store.add_labeler("Omar3839")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    by_key[(assignment["external_id"], labeler["name"])] = assignment
        for key, label in (
            (("t-1", "Sara3839"), "positive"),
            (("t-3", "Omar3839"), "negative"),
        ):
            self.store.submit(
                by_key[key]["id"],
                [{"label": label, "bbox": None, "coord": None}],
            )
        self.store.request_rework(
            by_key[("t-1", "Sara3839")]["id"], "=fix <3839> tone", "Lead3839"
        )
        self.store.request_rework(
            by_key[("t-3", "Omar3839")]["id"], "check spelling", "Lead3839"
        )
        self.store.edit_rework_note(
            by_key[("t-1", "Sara3839")]["id"],
            "fix tone and spelling",
            "=Lead <3839>",
        )
        self.store.edit_rework_note(
            by_key[("t-3", "Omar3839")]["id"], "=check <3839> names"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "rework_note_edited"
        ]
        self.assertEqual(len(events), 2)
        self.assertTrue(events[0]["detail"].startswith("task t-3:"))

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/rework-note-edits/print", page)
        self.assertIn(f"/batch/{self.main}/rework-note-edits.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework note edits", sheet)
        self.assertIn("Rework note edits 2", sheet)
        self.assertIn("task t-3:", sheet)
        self.assertIn("&#x27;check spelling&#x27;", sheet)
        self.assertIn("=check &lt;3839&gt; names", sheet)
        self.assertIn("task t-1:", sheet)
        self.assertIn("=fix &lt;3839&gt; tone", sheet)
        self.assertIn("fix tone and spelling", sheet)
        self.assertIn("=Lead &lt;3839&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertLess(sheet.index("task t-3:"), sheet.index("task t-1:"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/rework-note-edits.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "edited_by", "when", "median_rework_note_edits_per_actor"],
        )
        self.assertEqual([r[3] for r in rows[1:]], ["1.00", "1.00"])
        self.assertEqual(len(rows), 1 + 2)
        self.assertTrue(rows[1][0].startswith("task t-3:"))
        self.assertIn("'=check <3839> names'", rows[1][0])
        self.assertTrue(rows[2][0].startswith("task t-1:"))
        self.assertEqual([r[1] for r in rows[1:]], ["not recorded", "'=Lead <3839>"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Rework note edits 0", sheet)
        self.assertIn("No rework note has been edited", sheet)
        status, raw = day.get(f"/batch/{self.companion}/rework-note-edits.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [["detail", "edited_by", "when", "median_rework_note_edits_per_actor"]],
        )
        for path in (
            "/batch/999999/rework-note-edits/print",
            "/batch/999999/rework-note-edits.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
