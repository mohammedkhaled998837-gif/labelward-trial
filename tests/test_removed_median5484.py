"""Median removed assignments per task beside the register.

Hand-calculated first: 4 tasks, one labeler, overlap 0, so 4
assignments. Remove t-1/t-2/t-3, refill the gaps, remove t-1/t-3,
refill, remove t-1 again: per-task removals t-1=3, t-2=1, t-3=2
and t-4 never removed. Sorted counts 1/2/3, median 2.00 beside
"Removed assignments 6" on the batch screen and the printable
sheet, and 2.00 as the last column of every CSV row. t-4 is an
outside row, not an invented zero (with it the median would be
1.50). The companion batch removed nothing: median undefined,
never 0, CSV header only. Unit: counts 1/2 give exactly 3/2,
a removal with no task id is excluded, empty is None.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.removed_assignments_print import (
    median_removed_assignments_per_task,
    median_removed_assignments_per_task_text,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class RemovedMedian5484Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Removed median main")
        self.companion = make_batch(self.store, "Removed median companion")
        sara, _ = self.store.add_labeler("Sara5484")
        self.sara_id = int(sara["id"])
        for tasks in (("t-1", "t-2", "t-3"), ("t-1", "t-3"), ("t-1",)):
            outcome = self.store.assign_batch(self.main, [self.sara_id], 0)
            self.assertGreaterEqual(outcome["created"], len(tasks))
            for task in tasks:
                pending = [
                    a
                    for a in self.store.assignments_for_labeler(self.sara_id)
                    if a["external_id"] == task and a["batch_id"] == self.main
                ]
                self.assertEqual(len(pending), 1, task)
                self.assertTrue(self.store.remove_assignment(pending[0]["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register_screen_print_csv(self) -> None:
        day = self.day
        removed = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "assignment_removed"
        ]
        self.assertEqual(len(removed), 6)

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Removed assignments 6", page)
        self.assertIn("Median removed assignments per task: 2.00", page)

        status, sheet = day.get(f"/batch/{self.main}/removed-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Removed assignments 6", sheet)
        self.assertIn("Median removed assignments per task 2.00", sheet)
        self.assertIn("NIST/SEMATECH", sheet)

        status, raw = day.get(f"/batch/{self.main}/removed-assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "removed_by", "when", "median_removed_assignments_per_task"],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

    def test_none_is_undefined_never_zero(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.companion}")
        self.assertEqual(status, 200)
        self.assertIn("Removed assignments 0", page)
        self.assertIn("Median removed assignments per task: undefined", page)

        status, sheet = day.get(f"/batch/{self.companion}/removed-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Removed assignments 0", sheet)
        self.assertIn("Median removed assignments per task undefined", sheet)

        status, raw = day.get(f"/batch/{self.companion}/removed-assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "removed_by", "when", "median_removed_assignments_per_task"]],
        )

    def test_unit_exact_fraction(self) -> None:
        events = [{"item_id": 7}, {"item_id": 9}, {"item_id": 9}]
        self.assertEqual(median_removed_assignments_per_task(events), Fraction(3, 2))
        self.assertEqual(median_removed_assignments_per_task_text(events), "1.50")
        self.assertEqual(
            median_removed_assignments_per_task([{"item_id": None}, {"item_id": 7}]),
            Fraction(1),
        )
        self.assertIsNone(median_removed_assignments_per_task([]))
        self.assertEqual(median_removed_assignments_per_task_text([]), "undefined")


if __name__ == "__main__":
    unittest.main()
