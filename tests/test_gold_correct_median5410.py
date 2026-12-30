"""Median correct per gold task in one batch beside the register.

Hand-calculated first: gold tasks Alpha5410, Beta5410 and
Gamma5410 in one batch carry 3, 1 and 2 correct answers.
Correct counts per gold task sorted 1/2/3 give median 2.00
beside Gold tasks 3 and Correct 6, on the printed register and
every CSV row; Gamma5410 is withdrawn and still counts, as the
register totals already count it. Adding Delta5410 with 4
correct answers makes the counts 1/2/3/4, median (2+3)/2 =
2.50 beside Gold tasks 4 and Correct 10. A batch with no gold
task: median undefined, CSV header only with the new column
last. Every gold task named in the register counts, active or
withdrawn, each weighted equally; a gold task nobody answered
correctly counts its recorded zero, and with no gold task at
all the median is undefined, never zero. The median is the
middle count, or the mean of the two middle counts for an even
task count (NIST/SEMATECH e-Handbook 1.3.5.1); no typical
correct count is imposed. This is distinct from the median
gold-task correct rate and from answered per gold task across
batches.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.gold_tasks_print import median_correct_per_gold_task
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


class GoldCorrectMedian5410Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Gold5410")
        self.empty = make_batch(self.store, "Gold5410 empty")
        self.labelers: dict[str, int] = {}
        for name in ("Sara5410", "Omar5410", "Mona5410"):
            labeler, _ = self.store.add_labeler(name)
            self.labelers[name] = int(labeler["id"])
        for ext in ("Alpha5410", "Beta5410", "Gamma5410"):
            self.store.add_gold_task(
                self.batch, ext, f"gold {ext}", "positive", "QA lead"
            )
        created = self.store.assign_gold(
            self.batch, list(self.labelers.values()), "QA lead"
        )
        self.assertEqual(created, 9)
        answers = {
            "Sara5410": {
                "Alpha5410": "positive",
                "Beta5410": "positive",
                "Gamma5410": "positive",
            },
            "Omar5410": {
                "Alpha5410": "positive",
                "Beta5410": "negative",
                "Gamma5410": "positive",
            },
            "Mona5410": {
                "Alpha5410": "positive",
                "Beta5410": "negative",
                "Gamma5410": "negative",
            },
        }
        for name, by_ext in answers.items():
            self.answer(name, by_ext)
        gamma = next(
            g
            for g in self.store.list_gold(self.batch)
            if g["external_id"] == "Gamma5410"
        )
        self.store.set_gold_status(
            self.batch, gamma["item_id"], "withdrawn", "QA lead", "disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def answer(self, name: str, by_ext: dict[str, str]) -> None:
        queue = {
            a["external_id"]: a
            for a in self.store.assignments_for_labeler(self.labelers[name])
        }
        for ext, label in by_ext.items():
            status, _, loc = self.day.post_form(
                f"/assignment/{queue[ext]['id']}/submit", {"label": label}
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")

    def test_median_correct_per_gold_task(self) -> None:
        self.assertEqual(median_correct_per_gold_task([7, 1, 7, 12]), Fraction(7))
        self.assertEqual(median_correct_per_gold_task([2, 9, 4]), Fraction(4))
        self.assertEqual(median_correct_per_gold_task([3, 4]), Fraction(7, 2))
        self.assertEqual(median_correct_per_gold_task([0, 2]), Fraction(1))
        self.assertIsNone(median_correct_per_gold_task([]))

        gold = {
            g["external_id"]: g["correct"] for g in self.store.list_gold(self.batch)
        }
        self.assertEqual(gold, {"Alpha5410": 3, "Beta5410": 1, "Gamma5410": 2})
        status, sheet = self.day.get(f"/batch/{self.batch}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 3", sheet)
        self.assertIn("Correct 6", sheet)
        self.assertIn("Median correct per gold task: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(rows[0][-2], "median_correct_per_gold_task")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 3)

        labeler, _ = self.store.add_labeler("Karl5410")
        self.labelers["Karl5410"] = int(labeler["id"])
        self.store.add_gold_task(
            self.batch, "Delta5410", "gold Delta5410", "positive", "QA lead"
        )
        self.store.assign_gold(self.batch, list(self.labelers.values()), "QA lead")
        for name in self.labelers:
            self.answer(name, {"Delta5410": "positive"})
        gold = {
            g["external_id"]: g["correct"] for g in self.store.list_gold(self.batch)
        }
        self.assertEqual(gold["Delta5410"], 4)
        status, sheet = self.day.get(f"/batch/{self.batch}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 4", sheet)
        self.assertIn("Correct 10", sheet)
        self.assertIn("Median correct per gold task: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 4)

        status, sheet = self.day.get(f"/batch/{self.empty}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Median correct per gold task: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 11)
        self.assertEqual(rows[0][-2], "median_correct_per_gold_task")


if __name__ == "__main__":
    unittest.main()
