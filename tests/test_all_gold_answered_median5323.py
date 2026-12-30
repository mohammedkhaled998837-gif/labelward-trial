"""Median answered per gold task across batches beside the register.

Hand-calculated first: Alpha5323 carries one gold task answered
by 3 labelers, Beta5323 one answered by 1, Gamma5323 one
answered by 2. Answered counts per gold task sorted 1/2/3 give
median 2.00 beside Gold tasks 3 and Answered 6, on the printed
register and every CSV row, beside the median gold tasks per
batch (each batch carries one gold task, so 1.00). Adding
Delta5323 with one gold task answered by 4 labelers makes the
counts 1/2/3/4, median (2+3)/2 = 2.50 beside Gold tasks 4 and
Answered 10. Empty register: median undefined, CSV header only
with the new column last. Every gold task named in the register
counts, active or withdrawn, each weighted equally; a gold task
nobody answered counts its recorded zero, and with no gold task
at all the median is undefined, never zero. The median is the
middle count, or the mean of the two middle counts for an even
task count (NIST/SEMATECH e-Handbook 1.3.5.1); no typical
answered count is imposed. This is distinct from the median
answered per active gold task inside one batch.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_gold_tasks_print import (
    median_all_answered_per_gold_task,
)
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


class AllGoldAnsweredMedian5323Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def add_answered_gold(self, name: str, ext: str, answers: int) -> None:
        batch_id = make_batch(self.store, name)
        self.store.add_gold_task(batch_id, ext, f"gold {ext}", "positive", "QA lead")
        labeler_ids = []
        for index in range(1, answers + 1):
            labeler, _ = self.store.add_labeler(f"{name}L{index}")
            labeler_ids.append(labeler["id"])
        self.assertEqual(
            self.store.assign_gold(batch_id, labeler_ids, "QA lead"),
            answers,
        )
        for labeler_id in labeler_ids:
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(labeler_id)
            }
            status, _, loc = self.day.post_form(
                f"/assignment/{queue[ext]['id']}/submit",
                {"label": "positive"},
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")

    def test_median_beside_register_and_csv(self) -> None:
        day = self.day
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median answered per gold task across batches: undefined",
            sheet,
        )
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 10)
        self.assertEqual(rows[0][-2], "median_gold_tasks_per_batch")
        self.assertEqual(rows[0][-1], "median_all_answered_per_gold_task")

        self.add_answered_gold("Alpha5323", "A1", 3)
        self.add_answered_gold("Beta5323", "B1", 1)
        self.add_answered_gold("Gamma5323", "G1", 2)

        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 3", sheet)
        self.assertIn("Answered 6", sheet)
        self.assertIn("Median gold tasks per batch: 1.00", sheet)
        self.assertIn("Median answered per gold task across batches: 2.00", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-1], "median_all_answered_per_gold_task")
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual([r[-2] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 3)

        self.add_answered_gold("Delta5323", "D1", 4)
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 4", sheet)
        self.assertIn("Answered 10", sheet)
        self.assertIn("Median answered per gold task across batches: 2.50", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 4)

    def test_median_unit_counts(self) -> None:
        self.assertIsNone(median_all_answered_per_gold_task([]))
        self.assertEqual(median_all_answered_per_gold_task([3, 1, 2]), Fraction(2))
        self.assertEqual(
            median_all_answered_per_gold_task([3, 1, 2, 4]),
            Fraction(5, 2),
        )
        self.assertEqual(median_all_answered_per_gold_task([0]), Fraction(0))


if __name__ == "__main__":
    unittest.main()
