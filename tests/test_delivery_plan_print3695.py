"""Printable delivery plan sheet and CSV (Deliver screen plan).

Hand-calculated first: batch "=Plan <b>3695</b>", 4 tasks double
labeled Sara/Omar. p-1 both positive (agreed final), p-3
positive/negative adjudicated neutral, p-2 unanswered
(blocked, no final), p-4 excluded "duplicate <x>" by "=Lead".
Imported 4 = deliverable 2 + blocked 1 + excluded 1; final labels
agreed 1, adjudicated 1, single-labeled 0; open rework 0. The CSV
carries header + 4 rows with the batch formula cell escaped. The
sheet and CSV read the same delivery_plan rows as the Deliver
screen; the printed delivery note covers frozen versions, not
this plan.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class DeliveryPlanPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\np-1,one\np-2,two\np-3,three\np-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Plan <b>3695</b>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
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

    def test_printable_delivery_plan_same_rows_as_screen_and_csv(self) -> None:
        day, store = self.day, self.store
        self.answer("p-1", "Sara", "positive")
        self.answer("p-1", "Omar", "positive")
        self.answer("p-3", "Sara", "positive")
        self.answer("p-3", "Omar", "negative")
        store.adjudicate(
            self.items["p-3"]["id"],
            [{"label": "neutral", "bbox": None, "coord": None}],
            "mixed <evidence>",
            "Lead",
        )
        store.exclude_item(self.items["p-4"]["id"], "duplicate <x>", "=Lead")

        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Imported 4 = deliverable now 2 + blocked 1 + excluded 1", page)
        self.assertIn(f"/batch/{self.batch_id}/deliver/print", page)
        self.assertIn(f"/batch/{self.batch_id}/deliver.csv", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery plan", sheet)
        for text in (
            "Imported 4 = deliverable 2 + blocked 1 + excluded 1",
            "agreed 1",
            "adjudicated 1",
            "single-labeled 0",
            "Open rework 0",
            "=Plan &lt;b&gt;3695&lt;/b&gt;",
            "p-1",
            "deliverable",
            "final positive (agreed)",
            "p-2",
            "final neutral (adjudicated)",
            "p-3",
            "blocked",
            "p-4",
            "excluded",
            "duplicate &lt;x&gt;",
            "=Lead",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3695</b>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, raw = day.get(f"/batch/{self.batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(
            rows[0],
            [
                "batch",
                "task",
                "state",
                "detail",
                "deliverable_percent",
                "blocked_percent",
                "median_blocked_per_reason",
            ],
        )
        self.assertEqual([row[4] for row in rows[1:]], ["50.00"] * 4)
        self.assertEqual([row[5] for row in rows[1:]], ["25.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(rows[1][0], "'=Plan <b>3695</b>")
        self.assertEqual(
            [(row[1], row[2]) for row in rows[1:]],
            [
                ("p-1", "deliverable"),
                ("p-2", "blocked"),
                ("p-3", "deliverable"),
                ("p-4", "excluded"),
            ],
        )
        self.assertEqual(rows[1][3], "final positive (agreed)")
        self.assertEqual(rows[3][3], "final neutral (adjudicated)")
        self.assertIn("duplicate <x>", rows[4][3])
        self.assertIn("=Lead", rows[4][3])

    def test_unknown_batch(self) -> None:
        for path in ("/batch/999999/deliver/print", "/batch/999999/deliver.csv"):
            status, _ = self.day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
