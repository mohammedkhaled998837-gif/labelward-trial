"""Median blocked tasks per recorded reason in the delivery plan.

Hand-calculated first: 11 tasks double labeled Sara/Omar.
a-1..a-3 unanswered (awaiting labels, 3), d-1 positive/negative
(disagreement not adjudicated, 1), s-1/s-2 answered by Sara
only with Omar's pending assignment removed (single label not
accepted, 2), g-1..g-4 both positive (deliverable), x-1
excluded. Blocked reason counts 3/1/2 sorted 1/2/3, so the
median is 2.00 beside blocked 6, deliverable 4, excluded 1
outside the median. Sending g-1..g-4 back adds rework open 4;
counts 3/1/2/4 sorted 1/2/3/4, even median (2+3)/2 = 2.50
beside blocked 10. No blocked task is undefined, never 0, and
no typical blocked count is imposed.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.delivery_plan_print import median_blocked_per_reason
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]
TASKS = [
    "a-1",
    "a-2",
    "a-3",
    "d-1",
    "s-1",
    "s-2",
    "g-1",
    "g-2",
    "g-3",
    "g-4",
    "x-1",
]


class DeliveryPlanMedianBlockedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        text = "id,text\n" + "".join(f"{task},task {task}\n" for task in TASKS)
        result = parse_csv(text, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Plan5399", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara5399")
        omar, _ = self.store.add_labeler("Omar5399")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], len(TASKS))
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

    def test_median_blocked_per_reason_screen_print_csv(self) -> None:
        day, store = self.day, self.store
        self.answer("d-1", "Sara5399", "positive")
        self.answer("d-1", "Omar5399", "negative")
        for task in ("s-1", "s-2"):
            self.answer(task, "Sara5399", "positive")
            self.assertTrue(
                store.remove_assignment(self.by_key[(task, "Omar5399")]["id"])
            )
        for task in ("g-1", "g-2", "g-3", "g-4"):
            self.answer(task, "Sara5399", "positive")
            self.answer(task, "Omar5399", "positive")
        store.exclude_item(self.items["x-1"]["id"], "duplicate", "Lead5399")

        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("deliverable now 4 + blocked 6 + excluded 1", page)
        self.assertIn("Median blocked tasks per reason: 2.00", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Imported 11 = deliverable 4 + blocked 6 + excluded 1", sheet)
        self.assertIn("Median blocked tasks per reason: 2.00", sheet)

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
        self.assertEqual(len(rows), 12)
        self.assertEqual([row[5] for row in rows[1:]], ["54.55"] * 11)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 11)

        for task in ("g-1", "g-2", "g-3", "g-4"):
            store.request_rework(
                self.by_key[(task, "Sara5399")]["id"], "redo", "Lead5399"
            )

        status, page = day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("deliverable now 0 + blocked 10 + excluded 1", page)
        self.assertIn("Median blocked tasks per reason: 2.50", page)

        status, sheet = day.get(f"/batch/{self.batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Median blocked tasks per reason: 2.50", sheet)

        status, raw = day.get(f"/batch/{self.batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[5] for row in rows[1:]], ["90.91"] * 11)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 11)

    def test_helper_edges(self) -> None:
        self.assertIsNone(median_blocked_per_reason([]))
        self.assertIsNone(median_blocked_per_reason(["", "  "]))
        self.assertEqual(
            median_blocked_per_reason(["a"] * 7 + ["b"] + ["c"] * 7 + ["d"] * 12),
            Fraction(7),
        )
        self.assertEqual(
            median_blocked_per_reason(["a"] * 3 + ["b"] * 4), Fraction(7, 2)
        )
        self.assertEqual(median_blocked_per_reason(["a"] * 5), Fraction(5))


if __name__ == "__main__":
    unittest.main()
