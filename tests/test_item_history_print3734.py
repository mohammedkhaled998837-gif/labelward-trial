"""Printable task history sheet and CSV.

Hand-calculated first: Sara and Omar double-label 2 tasks.
t-0 Sara neutral, Omar negative -> adjudicated negative by lead:
    t-0 events = submitted 2 + adjudicated 1 = 3, corrections 0.
t-1 both positive, then excluded: events = submitted 2 +
    excluded 1 = 3. Markup escaped on the sheet, CSV formula
    cells escaped. Unknown task 404 on both routes.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class ItemHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_unknown_task_404(self) -> None:
        status, _ = self.day.get("/item/999999/history/print")
        self.assertEqual(status, 404)
        status, _ = self.day.get("/item/999999/history.csv")
        self.assertEqual(status, 404)

    def test_task_history_print_and_csv(self) -> None:
        sara, _ = self.store.add_labeler("=Sara <3734>")
        omar, _ = self.store.add_labeler("Omar3734")
        result = parse_csv("id,text\nt-0,first\nt-1,second\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Hist <3734>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        answers = {
            (sara["id"], "t-0"): "neutral",
            (omar["id"], "t-0"): "negative",
            (sara["id"], "t-1"): "positive",
            (omar["id"], "t-1"): "positive",
        }
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"],
                    [{"label": answers[(labeler["id"], assignment["external_id"])]}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["t-0"]["id"], [{"label": "negative"}], "sarcasm", "=Lead <3734>"
        )
        self.store.exclude_item(items["t-1"]["id"], "duplicate", "=Lead <3734>")

        # Screen first: task history shown, sheet/CSV linked.
        status, page = self.day.get(f"/item/{items['t-0']['id']}")
        self.assertEqual(status, 200)
        self.assertIn("Task history", page)
        self.assertIn(f"/item/{items['t-0']['id']}/history/print", page)
        self.assertIn(f"/item/{items['t-0']['id']}/history.csv", page)

        status, sheet = self.day.get(f"/item/{items['t-0']['id']}/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task history", sheet)
        self.assertIn("t-0", sheet)
        self.assertIn("=Hist &lt;3734&gt;", sheet)
        self.assertIn("Events 3", sheet)
        self.assertIn("submitted 2", sheet)
        self.assertIn("adjudicated 1", sheet)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("No final corrections yet", sheet)
        self.assertIn("=Sara &lt;3734&gt;", sheet)
        self.assertIn("=Lead &lt;3734&gt;", sheet)
        self.assertNotIn("t-1", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get(f"/item/{items['t-0']['id']}/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)  # header + 3 events
        flat = [cell for row in rows[1:] for cell in row]
        self.assertIn("'=Hist <3734>", flat)
        self.assertIn("'=Sara <3734>", flat)
        self.assertIn("adjudicated", flat)

        status, sheet = self.day.get(f"/item/{items['t-1']['id']}/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Events 3", sheet)
        self.assertIn("excluded 1", sheet)


if __name__ == "__main__":
    unittest.main()
