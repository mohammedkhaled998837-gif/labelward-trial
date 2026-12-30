"""Deliverable share of imported tasks beside the plan counts.

Hand-calculated first: 4 tasks double labeled Sara/Omar. p-1 both
positive (agreed final), p-3 positive/negative adjudicated
neutral, p-2 unanswered (blocked), p-4 excluded. Imported 4 =
deliverable 2 + blocked 1 + excluded 1, so the deliverable share
is 2/4 = 50.00% on the Deliver screen, the printable plan and
every plan CSV row. Adjudicating p-2 makes deliverable 3 of
4 = 75.00%. No imported tasks is undefined, never 0; zero
deliverable from imported tasks is a true 0.00%. No target
share is invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.pages.delivery_plan_print import deliverable_percent
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class DeliverableShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\np-1,one\np-2,two\np-3,three\np-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Share4975", "classification", LABELS, "csv", result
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

    def test_share_beside_counts_screen_print_and_csv(self) -> None:
        day, store = self.day, self.store
        self.answer("p-1", "Sara", "positive")
        self.answer("p-1", "Omar", "positive")
        self.answer("p-3", "Sara", "positive")
        self.answer("p-3", "Omar", "negative")
        store.adjudicate(
            self.items["p-3"]["id"],
            [{"label": "neutral", "bbox": None, "coord": None}],
            "mixed",
            "Lead",
        )
        store.exclude_item(self.items["p-4"]["id"], "duplicate", "Lead")

        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Imported 4 = deliverable now 2 + blocked 1 + excluded 1", page)
        self.assertIn("Deliverable share: 50.00%", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Imported 4 = deliverable 2 + blocked 1 + excluded 1", sheet)
        self.assertIn("Deliverable share: 50.00%", sheet)

        status, raw = day.get(f"/batch/{self.batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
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

        store.adjudicate(
            self.items["p-2"]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "decided",
            "Lead",
        )
        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Deliverable share: 75.00%", page)
        status, raw = day.get(f"/batch/{self.batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["75.00"] * 4)
        self.assertEqual([row[5] for row in rows[1:]], ["0.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["undefined"] * 4)

    def test_helper_edges(self) -> None:
        self.assertIsNone(deliverable_percent(0, 0))
        self.assertEqual(deliverable_percent(0, 7), Decimal("0.00"))
        self.assertEqual(deliverable_percent(1, 160), Decimal("0.63"))
        self.assertEqual(deliverable_percent(2, 7), Decimal("28.57"))
        self.assertEqual(deliverable_percent(4, 4), Decimal("100.00"))


if __name__ == "__main__":
    unittest.main()
