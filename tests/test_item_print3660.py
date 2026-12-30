"""Printable single-task page and CSV.

Hand-calculated first: batch "=Batch <b>3660</b>", task t-1 double
labeled, t-2 single. Sara answers t-1 positive, withdraws it (kept in
history), answers neutral, then corrects to positive: current
positive, original positive, history positive then neutral.
Omar answers negative. The adjudicated final is negative, by Lead,
reason "sarcasm <counts>". So the t-1 sheet shows assignments 2,
submitted 2, pending 0, cancelled annotations 0, final negative
(adjudicated), and the CSV carries header + 2 rows with the batch
formula cell escaped. Task t-2: assignments 1, submitted 0,
pending 1, cancelled 0, final none yet, named. The sheet and CSV
read the same item_state as the task screen.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class ItemPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,=Task <i>one</i>\nt-2,quiet task\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Batch <b>3660</b>", "classification", LABELS, "csv", result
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

    def test_printable_task_same_state_as_screen_and_csv(self) -> None:
        day, store = self.day, self.store
        item_id = self.items["t-1"]["id"]
        self.answer("t-1", "Sara", "positive")
        store.withdraw_label(self.by_key[("t-1", "Sara")]["id"], "Sara")
        self.answer("t-1", "Sara", "neutral")
        self.answer("t-1", "Sara", "positive")
        self.answer("t-1", "Omar", "negative")
        store.adjudicate(
            item_id,
            [{"label": "negative", "bbox": None, "coord": None}],
            "sarcasm <counts>",
            "Lead",
        )

        status, page = day.get(f"/item/{item_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/item/{item_id}/print", page)
        self.assertIn(f"/item/{item_id}.csv", page)

        status, sheet = day.get(f"/item/{item_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task", sheet)
        for text in (
            "Assignments 2",
            "Submitted 2",
            "Pending 0",
            "Cancelled annotations 0",
            "=Batch &lt;b&gt;3660&lt;/b&gt;",
            "t-1",
            "=Task &lt;i&gt;one&lt;/i&gt;",
            "Sara",
            "current: positive; original: positive",
            "Omar",
            "current: negative; original: negative",
            "Final label: <strong>negative</strong>",
            "adjudicated, by Lead — sarcasm &lt;counts&gt;",
            "Cancelled annotations (never counted as labels): none",
            "Not excluded.",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3660</b>", sheet)
        self.assertNotIn("<i>one</i>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw, _ = day.request("GET", f"/item/{item_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 2)
        by_labeler = {row["labeler"]: row for row in rows}
        sara = by_labeler["Sara"]
        self.assertEqual(sara["batch"], "'=Batch <b>3660</b>")
        self.assertEqual(sara["task"], "t-1")
        self.assertEqual(sara["status"], "submitted")
        self.assertEqual(sara["current"], "positive")
        self.assertEqual(sara["original"], "positive")
        self.assertIn("positive", sara["history"])
        self.assertIn("neutral", sara["history"])
        self.assertEqual(sara["final"], "negative")
        self.assertEqual(sara["final_provenance"], "adjudicated")
        self.assertEqual(sara["final_by"], "Lead")
        self.assertEqual(sara["final_reason"], "sarcasm <counts>")
        self.assertEqual(sara["cancelled_annotations"], "0")
        omar = by_labeler["Omar"]
        self.assertEqual(omar["current"], "negative")
        self.assertEqual(omar["original"], "negative")

    def test_unanswered_task_and_unknown_task(self) -> None:
        day = self.day
        item_id = self.items["t-2"]["id"]
        status, sheet = day.get(f"/item/{item_id}/print")
        self.assertEqual(status, 200)
        for text in (
            "Assignments 1",
            "Submitted 0",
            "Pending 1",
            "Cancelled annotations 0",
            "Final label: <strong>none yet",
            "no answer yet",
            "Cancelled annotations (never counted as labels): none",
        ):
            self.assertIn(text, sheet)
        status, raw, _ = day.request("GET", f"/item/{item_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")
        self.assertEqual(rows[0]["current"], "")
        self.assertEqual(rows[0]["final"], "")
        self.assertEqual(rows[0]["cancelled_annotations"], "0")

        status, _ = day.get("/item/999999/print")
        self.assertEqual(status, 404)
        status, _, _ = day.request("GET", "/item/999999.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
