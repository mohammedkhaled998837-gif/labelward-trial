"""Printable tasks sheet.

Hand-calculated first: 4 tasks =A1, <A2>, A3, A4; =Sara and
<Omar> double-label. =A1 both positive -> final positive, agreed.
<A2> =Sara negative, <Omar> positive, adjudicated negative ->
final negative, adjudicated. A3 =Sara positive only -> no final.
A4 excluded -> no final. Tasks 4, final 2, no final 2.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("=Sara")
        self.omar, _ = self.store.add_labeler("<Omar>")
        lines = [
            "id,text",
            "=A1,first message",
            "<A2>,second message",
            "A3,third message",
            "A4,fourth message",
        ]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=tasks <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        answers = {
            (self.sara["id"], "=A1"): "positive",
            (self.omar["id"], "=A1"): "positive",
            (self.sara["id"], "<A2>"): "negative",
            (self.omar["id"], "<A2>"): "positive",
            (self.sara["id"], "A3"): "positive",
        }
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                label = answers.get((labeler["id"], assignment["external_id"]))
                if label:
                    self.store.submit(assignment["id"], [{"label": label}])
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["<A2>"]["id"], [{"label": "negative"}], "clear", "QA lead"
        )
        self.store.exclude_item(items["A4"]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_tasks_as_screen_and_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        quality = self.store.quality(batch_id)
        self.assertEqual(quality["items_total"], 4)
        self.assertEqual(quality["final_total"], 2)
        status, page = day.get(f"/batch/{batch_id}/items")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/items/print", page)
        self.assertIn(f"/batch/{batch_id}/items.csv", page)
        status, sheet = day.get(f"/batch/{batch_id}/items/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable tasks", sheet)
        self.assertIn("=tasks &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("Tasks 4", sheet)
        self.assertIn("Final 2", sheet)
        self.assertIn("No final 2", sheet)
        self.assertIn("=A1", sheet)
        self.assertIn("&lt;A2&gt;", sheet)
        self.assertNotIn("<A2>", sheet)
        self.assertIn("=Sara: positive", sheet)
        self.assertIn("&lt;Omar&gt;: positive", sheet)
        self.assertIn("agreed", sheet)
        self.assertIn("adjudicated", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        # CSV carries the same four tasks, formula cells escaped.
        status, raw = day.get(f"/batch/{batch_id}/items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        by_task = {row["task"]: row for row in rows}
        self.assertEqual(by_task["'=A1"]["final"], "positive")
        self.assertEqual(by_task["'=A1"]["provenance_or_why_no_final"], "agreed")
        self.assertEqual(by_task["<A2>"]["final"], "negative")
        self.assertEqual(by_task["<A2>"]["provenance_or_why_no_final"], "adjudicated")
        self.assertEqual(by_task["A3"]["final"], "")
        self.assertTrue(by_task["A3"]["provenance_or_why_no_final"])
        self.assertEqual(by_task["A4"]["final"], "")
        self.assertIn("excluded", by_task["A4"]["provenance_or_why_no_final"])
        self.assertIn("'=Sara: positive", by_task["'=A1"]["answers"])

    def test_unknown_and_archived_and_empty(self) -> None:
        day = self.day
        for path in ("/batch/999999/items/print", "/batch/999999/items.csv"):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)
        # Archive needs every task finished: finish A3 by Omar too,
        # then the sheet prints named archived with the same rows.
        for assignment in self.store.assignments_for_labeler(self.omar["id"]):
            if assignment["external_id"] == "A3":
                self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.archive_batch(self.batch_id, "QA lead", "week closed")
        status, sheet = day.get(f"/batch/{self.batch_id}/items/print")
        self.assertEqual(status, 200)
        self.assertIn("Archived", sheet)
        self.assertIn("Tasks 4", sheet)
        self.assertIn("Final 3", sheet)


if __name__ == "__main__":
    unittest.main()
