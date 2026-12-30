"""Printable batch event log sheet and CSV.

Hand-calculated first: batch "=Batch <b>3672</b>", task e-1 double
labeled, e-2 single. Sara answers e-1 positive, Omar negative, and
the Lead adjudicates negative with reason "sarcasm <counts>". The
batch event log, newest first, is adjudicated (Lead), submitted
(Omar), submitted (Sara): events 3, kinds adjudicated 1 and
submitted 2. The CSV carries header + 3 rows with the batch formula
cell escaped. A fresh batch with no answers has events 0, named
empty, and a header-only CSV. The sheet and CSV read the same
list_events rows as the batch screen's Recent events.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class EventsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\ne-1,hello\ne-2,quiet task\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Batch <b>3672</b>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        self.items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.by_key = {}
        for labeler in self.store.list_labelers():
            for a in self.store.assignments_for_labeler(labeler["id"]):
                if a["batch_id"] == batch_id:
                    self.by_key[(a["external_id"], labeler["name"])] = a

    def tearDown(self) -> None:
        self.day.close()

    def answer(self, external_id: str, name: str, label: str) -> None:
        self.store.submit(
            self.by_key[(external_id, name)]["id"],
            [{"label": label, "bbox": None, "coord": None}],
        )

    def test_printable_event_log_same_rows_as_screen_and_csv(self) -> None:
        day, store = self.day, self.store
        self.answer("e-1", "Sara", "positive")
        self.answer("e-1", "Omar", "negative")
        store.adjudicate(
            self.items["e-1"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "sarcasm <counts>",
            "Lead",
        )

        status, page = day.get(f"/batch/{self.batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/events/print", page)
        self.assertIn(f"/batch/{self.batch_id}/events.csv", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable event log", sheet)
        for text in (
            "Events 3",
            "adjudicated 1",
            "submitted 2",
            "=Batch &lt;b&gt;3672&lt;/b&gt;",
            "Lead",
            "task e-1: negative — sarcasm &lt;counts&gt;",
            "Omar",
            "Sara",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3672</b>", sheet)
        self.assertLess(sheet.index("adjudicated"), sheet.index("Omar"))
        self.assertLess(sheet.index("Omar"), sheet.index("Sara"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, raw = day.get(f"/batch/{self.batch_id}/events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            rows[0],
            [
                "batch",
                "event_id",
                "kind",
                "actor",
                "detail",
                "item_id",
                "at",
                "median_events_per_kind",
            ],
        )
        self.assertEqual(rows[1][0], "'=Batch <b>3672</b>")
        self.assertEqual(
            [row[2] for row in rows[1:]], ["adjudicated", "submitted", "submitted"]
        )
        self.assertEqual([row[3] for row in rows[1:]], ["Lead", "Omar", "Sara"])
        self.assertEqual(rows[1][4], "task e-1: negative — sarcasm <counts>")

    def test_empty_and_unknown_batch(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.batch_id}/events/print")
        self.assertEqual(status, 200)
        self.assertIn("Events 0", sheet)
        self.assertIn("No events yet.", sheet)
        status, raw = day.get(f"/batch/{self.batch_id}/events.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in ("/batch/999999/events/print", "/batch/999999/events.csv"):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
