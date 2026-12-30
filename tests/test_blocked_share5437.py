"""Blocked share of imported tasks beside the delivery plan counts.

Hand-calculated first: 7 tasks double labeled Sara/Omar. p-1 both
positive (agreed final), p-2 positive/negative adjudicated
neutral, p-3, p-4 and p-5 unanswered (blocked), p-6 and p-7
excluded. Imported 7 = deliverable 2 + blocked 3 + excluded 2,
so the blocked share is 3/7 = 42.857... = 42.86% two decimals
half-up, beside the deliverable share 2/7 = 28.57%, on the
Deliver screen, the printable plan and every plan CSV row
(blocked_percent, then median_blocked_per_reason last). Adjudicating p-3 makes blocked
2 of 7 = 28.57%. No imported tasks is undefined, never 0; zero
blocked from imported tasks is a true 0.00%. No target share is
invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.pages.delivery_plan_print import blocked_percent
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class BlockedShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv(
            "id,text\np-1,one\np-2,two\np-3,three\np-4,four\n"
            "p-5,five\np-6,six\np-7,seven\n",
            LABELS,
        )
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Blocked5437", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 7)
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
        self.answer("p-2", "Sara", "positive")
        self.answer("p-2", "Omar", "negative")
        store.adjudicate(
            self.items["p-2"]["id"],
            [{"label": "neutral", "bbox": None, "coord": None}],
            "mixed",
            "Lead",
        )
        store.exclude_item(self.items["p-6"]["id"], "duplicate", "Lead")
        store.exclude_item(self.items["p-7"]["id"], "duplicate", "Lead")

        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Imported 7 = deliverable now 2 + blocked 3 + excluded 2", page)
        self.assertIn("Blocked share: 42.86%", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Imported 7 = deliverable 2 + blocked 3 + excluded 2", sheet)
        self.assertIn("Blocked share: 42.86%", sheet)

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
        self.assertEqual([row[4] for row in rows[1:]], ["28.57"] * 7)
        self.assertEqual([row[5] for row in rows[1:]], ["42.86"] * 7)
        self.assertEqual([row[6] for row in rows[1:]], ["3.00"] * 7)

        store.adjudicate(
            self.items["p-3"]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "decided",
            "Lead",
        )
        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Blocked share: 28.57%", page)
        status, raw = day.get(f"/batch/{self.batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[5] for row in rows[1:]], ["28.57"] * 7)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 7)

    def test_helper_edges(self) -> None:
        self.assertIsNone(blocked_percent(0, 0))
        self.assertEqual(blocked_percent(0, 7), Decimal("0.00"))
        self.assertEqual(blocked_percent(1, 160), Decimal("0.63"))
        self.assertEqual(blocked_percent(3, 7), Decimal("42.86"))
        self.assertEqual(blocked_percent(7, 7), Decimal("100.00"))


if __name__ == "__main__":
    unittest.main()
