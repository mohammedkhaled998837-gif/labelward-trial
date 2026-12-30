"""Median assigned per gold task in one batch's gold register.

Hand-calculated first: gold tasks in one batch carrying 3, 1 and
2 assignments (each withdrawn after assigning so the next gold
task's assignment does not fill it), sorted 1/2/3, so the median
assigned per gold task is 2.00 beside Gold tasks 3 and Assigned
6, on the printable register and every CSV row. Adding a fourth
gold task carrying 4 assignments makes the counts 1/2/3/4, so
the even median is (2+3)/2 = 2.50 beside Gold tasks 4 and
Assigned 10. A batch with no gold task is undefined and its CSV
is the header only, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.gold_tasks_print import median_assigned_per_gold_task
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class GoldAssignedMedian5407Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ("Sara5407", "Omar5407", "Mona5407", "Karl5407"):
            self.store.add_labeler(name)
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.main = make_batch(self.store, "Gold5407")
        self.empty = make_batch(self.store, "Gold5407 empty")

    def tearDown(self) -> None:
        self.day.close()

    def add_gold(self, ext: str, names: list[str]) -> None:
        self.store.add_gold_task(self.main, ext, ext, "positive", "QA lead")
        created = self.store.assign_gold(
            self.main, [self.labelers[name] for name in names], "QA lead"
        )
        self.assertEqual(created, len(names))
        item_id = next(
            g["item_id"]
            for g in self.store.list_gold(self.main)
            if g["external_id"] == ext
        )
        self.store.set_gold_status(
            self.main, item_id, "withdrawn", "QA lead", "counted5407"
        )

    def test_median_assigned_per_gold_task(self) -> None:
        self.add_gold("g-5407a", ["Sara5407", "Omar5407", "Mona5407"])
        self.add_gold("g-5407b", ["Sara5407"])
        self.add_gold("g-5407c", ["Sara5407", "Omar5407"])
        counts = sorted(g["assigned"] for g in self.store.list_gold(self.main))
        self.assertEqual(counts, [1, 2, 3])

        status, sheet = self.day.get(f"/batch/{self.main}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 3", sheet)
        self.assertIn("Assigned 6", sheet)
        self.assertIn("Median assigned per gold task: 2.00", sheet)

        status, raw = self.day.get(f"/batch/{self.main}/gold-tasks.csv")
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
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 3)

        self.add_gold("g-5407d", ["Sara5407", "Omar5407", "Mona5407", "Karl5407"])
        status, sheet = self.day.get(f"/batch/{self.main}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 4", sheet)
        self.assertIn("Assigned 10", sheet)
        self.assertIn("Median assigned per gold task: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.main}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 4)

        status, sheet = self.day.get(f"/batch/{self.empty}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Median assigned per gold task: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_assigned_per_gold_task")
        self.assertEqual(len(rows[0]), 11)

    def test_median_unit(self) -> None:
        self.assertIsNone(median_assigned_per_gold_task([]))
        self.assertEqual(median_assigned_per_gold_task([0]), Fraction(0))
        self.assertEqual(median_assigned_per_gold_task([7, 1, 7, 12]), Fraction(7))
        self.assertEqual(median_assigned_per_gold_task([3, 4]), Fraction(7, 2))


if __name__ == "__main__":
    unittest.main()
