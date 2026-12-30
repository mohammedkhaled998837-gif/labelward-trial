"""Median events per kind beside the batch event-log kind counts.

Hand-calculated first: Sara and Omar answer task e-1 and the Lead
adjudicates it, so the whole log is adjudicated 1 and submitted
2. Kind counts sorted 1/2 give median (1 + 2) / 2 = 1.50 beside
Events 3 on the batch screen, the printable log and every CSV
row. A batch with no events has an undefined median, never 0,
and kinds with no event are not invented rows.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.events_print import median_events_per_kind
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class MedianEventsPerKindTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\ne-1,hello\ne-2,quiet task\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Batch 4930", "classification", LABELS, "csv", result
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

    def test_median_events_per_kind_screen_print_csv(self) -> None:
        self.answer("e-1", "Sara", "positive")
        self.answer("e-1", "Omar", "negative")
        self.store.adjudicate(
            self.items["e-1"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "sarcasm",
            "Lead",
        )

        status, page = self.day.get(f"/batch/{self.batch_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median events per kind: 1.50", page)

        status, sheet = self.day.get(f"/batch/{self.batch_id}/events/print")
        self.assertEqual(status, 200)
        self.assertIn("Events 3", sheet)
        self.assertIn("Median events per kind 1.50", sheet)

        status, raw = self.day.get(f"/batch/{self.batch_id}/events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertIn("median_events_per_kind", rows[0])
        column = rows[0].index("median_events_per_kind")
        self.assertEqual([row[column] for row in rows[1:]], ["1.50"] * 3)

    def test_empty_undefined_and_odd_counts(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}")
        self.assertEqual(status, 200)
        self.assertIn("Median events per kind: undefined", page)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/events/print")
        self.assertEqual(status, 200)
        self.assertIn("Median events per kind undefined", sheet)
        self.assertIsNone(median_events_per_kind([]))
        events = [{"kind": kind} for kind in ("a", "a", "a", "b", "c", "c")]
        median = median_events_per_kind(events)
        self.assertIsNotNone(median)
        assert median is not None
        self.assertEqual(format(median, ".2f"), "2.00")


if __name__ == "__main__":
    unittest.main()
