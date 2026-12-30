"""Median answered per gold task in one batch's gold register.

Hand-calculated first: four labelers Alpha5405, Beta5405,
Gamma5405 and Delta5405. Odd batch: gold tasks answered by
3, 1 and 2 labelers, sorted 1/2/3, so the median answered per
gold task is 2.00 beside Gold tasks 3 and Answered 6, on the
printed register and every CSV row. Even batch: gold tasks
answered by 4, 1, 2 and 3, sorted 1/2/3/4, so the even median
is (2+3)/2 = 2.50 beside Gold tasks 4 and Answered 10. A batch
with no gold task is undefined, never zero, and its CSV is the
header only (8 columns, the median last). Every gold task in
the register counts, active or withdrawn; a gold task nobody
answered counts its recorded zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.gold_tasks_print import median_answered_per_gold_task
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
NAMES = ("Alpha5405", "Beta5405", "Gamma5405", "Delta5405")


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class GoldAnsweredMedianTaskTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in NAMES:
            self.store.add_labeler(name)
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}

    def tearDown(self) -> None:
        self.day.close()

    def build(self, name: str, answered_by: dict[str, tuple[str, ...]]) -> int:
        batch_id = make_batch(self.store, name)
        for ext in answered_by:
            self.store.add_gold_task(batch_id, ext, "text", "positive", "QA lead")
        created = self.store.assign_gold(
            batch_id, [self.labelers[n] for n in NAMES], "QA lead"
        )
        self.assertEqual(created, 4 * len(answered_by))
        for ext, names in answered_by.items():
            for labeler in names:
                queue = {
                    a["external_id"]: a
                    for a in self.store.assignments_for_labeler(self.labelers[labeler])
                    if a["batch_id"] == batch_id
                }
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit",
                    {"label": "positive"},
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        return batch_id

    def test_median_answered_per_gold_task(self) -> None:
        odd = self.build(
            "Gold5405 odd",
            {
                "g-5405a": NAMES[:3],
                "g-5405b": NAMES[:1],
                "g-5405c": NAMES[:2],
            },
        )
        status, sheet = self.day.get(f"/batch/{odd}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 3", sheet)
        self.assertIn("Answered 6", sheet)
        self.assertIn("Median answered per gold task: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{odd}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "task",
                "text",
                "expected",
                "status",
                "assigned",
                "answered",
                "correct",
                "median_gold_answered_per_active_task",
                "median_answered_per_gold_task",
                "median_correct_per_gold_task",
                "median_assigned_per_gold_task",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertTrue(
            all(row[-4:] == ["2.00", "2.00", "2.00", "4.00"] for row in rows[1:])
        )

        even = self.build(
            "Gold5405 even",
            {
                "g-5405d": NAMES[:4],
                "g-5405e": NAMES[:1],
                "g-5405f": NAMES[:2],
                "g-5405g": NAMES[:3],
            },
        )
        status, sheet = self.day.get(f"/batch/{even}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 4", sheet)
        self.assertIn("Answered 10", sheet)
        self.assertIn("Median answered per gold task: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{even}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertTrue(
            all(row[-4:] == ["2.50", "2.50", "2.50", "4.00"] for row in rows[1:])
        )

        empty = make_batch(self.store, "Gold5405 empty")
        status, sheet = self.day.get(f"/batch/{empty}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Median answered per gold task: undefined", sheet)
        status, raw = self.day.get(f"/batch/{empty}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 11)
        self.assertEqual(rows[0][-3], "median_answered_per_gold_task")

    def test_median_unit(self) -> None:
        self.assertEqual(median_answered_per_gold_task([7, 1, 7, 12]), Fraction(7))
        self.assertEqual(median_answered_per_gold_task([2, 9, 4]), Fraction(4))
        self.assertEqual(median_answered_per_gold_task([3, 4]), Fraction(7, 2))
        self.assertEqual(median_answered_per_gold_task([5]), Fraction(5))
        self.assertEqual(median_answered_per_gold_task([0]), Fraction(0))
        self.assertIsNone(median_answered_per_gold_task([]))


if __name__ == "__main__":
    unittest.main()
