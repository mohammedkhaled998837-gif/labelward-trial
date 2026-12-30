"""Median answered per active gold task in one batch.

Hand-calculated first: active gold tasks in one batch were
answered 3, 1 and 2 times, while a withdrawn gold task was
answered 4 times and stays outside. Sorted active counts
1/2/3, so the median is 2.00 beside Gold tasks 4, Active 3
and Answered 10 on the printable gold tasks sheet and every
CSV row. Adding an active gold task answered 4 times makes
the active counts 1/2/3/4, so the even median is
(2+3)/2 = 2.50 beside Gold tasks 5 and Active 4. A batch
with no gold task has no active gold task, so the median is
undefined, never 0, and its CSV is the header only.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.gold_tasks_print import (
    median_gold_answered_per_active_task,
)
from labelward.store import Store
from labelward.store_gold import GoldRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def gold5383(status: str, answered: int) -> GoldRow:
    return cast(GoldRow, {"status": status, "answered": answered})


def make_batch5383(store: Store, name: str) -> int:
    result = parse_csv("id,text\n1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class GoldAnsweredMedianActive5383Test(unittest.TestCase):
    def test_median_answered_per_active_gold_task(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            names = ["A5383", "B5383", "C5383", "D5383"]
            for name in names:
                store.add_labeler(name)
            labelers = {e["name"]: e["id"] for e in store.list_labelers()}
            batch = make_batch5383(store, "Gold median 5383")
            empty = make_batch5383(store, "Gold median empty 5383")
            for ext in ("g1-5383", "g2-5383", "g3-5383", "g4-5383"):
                store.add_gold_task(batch, ext, f"text {ext}", "positive", "Lead5383")
            created = store.assign_gold(
                batch, [labelers[name] for name in names], "Lead5383"
            )
            self.assertEqual(created, 16)
            answers = {
                "A5383": ("g1-5383", "g2-5383", "g3-5383", "g4-5383"),
                "B5383": ("g1-5383", "g3-5383", "g4-5383"),
                "C5383": ("g1-5383", "g4-5383"),
                "D5383": ("g4-5383",),
            }
            for name, exts in answers.items():
                queue = {
                    a["external_id"]: a
                    for a in store.assignments_for_labeler(labelers[name])
                }
                for ext in exts:
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[ext]['id']}/submit",
                        {"label": "positive"},
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")
            item4 = next(
                g["item_id"]
                for g in store.list_gold(batch)
                if g["external_id"] == "g4-5383"
            )
            store.set_gold_status(batch, item4, "withdrawn", "Lead5383", "disputed")

            status, sheet = day.get(f"/batch/{batch}/gold-tasks/print")
            self.assertEqual(status, 200)
            self.assertIn("Gold tasks 4", sheet)
            self.assertIn("Active 3", sheet)
            self.assertIn("Answered 10", sheet)
            self.assertIn("Median answered per active gold task: 2.00", sheet)
            status, raw = day.get(f"/batch/{batch}/gold-tasks.csv")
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
            self.assertEqual(len(rows), 5)
            for row in rows[1:]:
                self.assertEqual(row[-4:], ["2.00", "2.50", "2.50", "4.00"], row)

            store.add_gold_task(
                batch, "g5-5383", "text g5-5383", "positive", "Lead5383"
            )
            created = store.assign_gold(
                batch, [labelers[name] for name in names], "Lead5383"
            )
            self.assertEqual(created, 4)
            for name in names:
                queue = {
                    a["external_id"]: a
                    for a in store.assignments_for_labeler(labelers[name])
                }
                status, _, loc = day.post_form(
                    f"/assignment/{queue['g5-5383']['id']}/submit",
                    {"label": "positive"},
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
            status, sheet = day.get(f"/batch/{batch}/gold-tasks/print")
            self.assertEqual(status, 200)
            self.assertIn("Gold tasks 5", sheet)
            self.assertIn("Active 4", sheet)
            self.assertIn("Median answered per active gold task: 2.50", sheet)
            status, raw = day.get(f"/batch/{batch}/gold-tasks.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 6)
            for row in rows[1:]:
                self.assertEqual(row[-4:], ["2.50", "3.00", "3.00", "4.00"], row)

            status, sheet = day.get(f"/batch/{empty}/gold-tasks/print")
            self.assertEqual(status, 200)
            self.assertIn("Gold tasks 0", sheet)
            self.assertIn("Median answered per active gold task: undefined", sheet)
            status, raw = day.get(f"/batch/{empty}/gold-tasks.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows[0][-4:],
                [
                    "median_gold_answered_per_active_task",
                    "median_answered_per_gold_task",
                    "median_correct_per_gold_task",
                    "median_assigned_per_gold_task",
                ],
            )
            self.assertEqual(len(rows), 1)
        finally:
            day.close()

    def test_median_unit_counts(self) -> None:
        rows = [
            gold5383("active", 7),
            gold5383("active", 1),
            gold5383("active", 7),
            gold5383("active", 12),
            gold5383("withdrawn", 100),
        ]
        self.assertEqual(median_gold_answered_per_active_task(rows), Fraction(7))
        self.assertEqual(
            median_gold_answered_per_active_task(
                [gold5383("active", 2), gold5383("active", 9), gold5383("active", 4)]
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_gold_answered_per_active_task(
                [gold5383("active", 3), gold5383("active", 4)]
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_gold_answered_per_active_task([gold5383("active", 0)]),
            Fraction(0),
        )
        self.assertIsNone(median_gold_answered_per_active_task([]))
        self.assertIsNone(
            median_gold_answered_per_active_task([gold5383("withdrawn", 5)])
        )


if __name__ == "__main__":
    unittest.main()
