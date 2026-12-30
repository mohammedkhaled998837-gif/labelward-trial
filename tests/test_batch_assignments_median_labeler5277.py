"""Median assignments per labeler in one batch, beside the register.

Hand-calculated first: 4 tasks, overlap 1 between Sara5277 and
Omar5277. Sara5277 holds 3 assignments (t-1/t-2/t-4 primary) and
Omar5277 holds 2 (t-1 overlap, t-3 primary): sorted counts 2/3,
even median (2+3)/2 = 2.50 beside Assignments 5, on the print
sheet and every CSV row. A labeler holding no assignment in the
batch is not invented as a zero; the unassigned companion batch
is undefined with a header-only CSV. Unit counts 3/1/2 sort to
1/2/3, median 2; adding a labeler with 4 gives 1/2/3/4, median
(2+3)/2 = 5/2.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.batch_assignments_print import (
    median_batch_assignments_per_labeler,
    median_batch_assignments_per_labeler_text,
)
from labelward.store import Store
from labelward.store_batches_assign import BatchAssignmentRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def rows_for(counts: list[int]) -> list[BatchAssignmentRow]:
    rows: list[BatchAssignmentRow] = []
    for labeler_id, count in enumerate(counts, start=1):
        for _ in range(count):
            rows.append(cast(BatchAssignmentRow, {"labeler_id": labeler_id}))
    return rows


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class BatchAssignmentsMedianLabelerTest(unittest.TestCase):
    def test_median_counts_by_hand(self) -> None:
        self.assertEqual(
            median_batch_assignments_per_labeler(rows_for([3, 1, 2])),
            Fraction(2),
        )
        self.assertEqual(
            median_batch_assignments_per_labeler(rows_for([3, 1, 2, 4])),
            Fraction(5, 2),
        )
        self.assertIsNone(median_batch_assignments_per_labeler([]))
        self.assertEqual(median_batch_assignments_per_labeler_text([]), "undefined")

    def test_print_and_csv_carry_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            main = make_batch(store, "Median5277 main")
            companion = make_batch(store, "Median5277 companion")
            sara, _ = store.add_labeler("Sara5277")
            omar, _ = store.add_labeler("Omar5277")
            store.add_labeler("Quiet5277")
            outcome = store.assign_batch(main, [sara["id"], omar["id"]], 1)
            self.assertEqual(outcome["created"], 5)

            status, sheet = day.get(f"/batch/{main}/assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 5", sheet)
            self.assertIn("Median assignments per labeler: 2.50", sheet)

            status, raw = day.get(f"/batch/{main}/assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows[0],
                [
                    "task",
                    "labeler",
                    "kind",
                    "status",
                    "instruction_version",
                    "created",
                    "median_batch_assignments_per_labeler",
                    "median_batch_assignments_per_task",
                ],
            )
            self.assertEqual(len(rows), 1 + 5)
            self.assertEqual([r[-2] for r in rows[1:]], ["2.50"] * 5)
            # Task counts 2/1/1/1: median (1+1)/2 = 1.00 by hand.
            self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 5)

            status, sheet = day.get(f"/batch/{companion}/assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per labeler: undefined", sheet)
            status, raw = day.get(f"/batch/{companion}/assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(rows[0]), 8)
            self.assertEqual(rows[0][-2], "median_batch_assignments_per_labeler")
            self.assertEqual(rows[0][-1], "median_batch_assignments_per_task")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
