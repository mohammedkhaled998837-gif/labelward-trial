"""Median assignments per batch across batches, by hand first.

Alpha5321 carries 3 assignments, Beta5321 carries 1 and
Gamma5321 carries 2, and Quiet5321 carries none and is not
invented as a zero: sorted counts 1/2/3, so the median is 2.00
beside Assignments 6 on the printable register and every CSV
row. The labelers differ from the batches on purpose: Sara5321
holds Alpha5321 and Beta5321 (4 assignments) and Omar5321 holds
Gamma5321 (2), so the per-labeler median beside it is 3.00, not
the same number. Adding Delta5321 with 4 assignments makes the
batch counts 1/2/3/4, so the even median is (2+3)/2 = 2.50
beside Assignments 10. An empty register is undefined with a
header-only CSV carrying the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.all_assignments_print import (
    median_all_assignments_per_batch,
)
from labelward.store import Store
from labelward.store_batches_assign import AllAssignmentRow4054
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_assigned5321(
    store: Store, batch_name: str, labeler_id: int, tasks: int
) -> None:
    lines = ["id,text"] + [f"t-{i},task {i}" for i in range(1, tasks + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        batch_name, "classification", LABELS, "csv", result
    )
    outcome = store.assign_batch(int(batch_id), [labeler_id], 0)
    assert outcome["created"] == tasks, outcome


def assignment_row(batch_id: int) -> AllAssignmentRow4054:
    return cast(AllAssignmentRow4054, {"batch_id": batch_id})


class AllAssignmentsMedianBatch5321Test(unittest.TestCase):
    def test_median_assignments_per_batch(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara5321")
            omar, _ = store.add_labeler("Omar5321")
            make_assigned5321(store, "Alpha5321", sara["id"], 3)
            make_assigned5321(store, "Beta5321", sara["id"], 1)
            make_assigned5321(store, "Gamma5321", omar["id"], 2)
            lines = ["id,text", "t-1,task 1"]
            result = parse_csv("\n".join(lines) + "\n", LABELS)
            assert not result["errors"], result["errors"]
            store.create_batch_from_import(
                "Quiet5321", "classification", LABELS, "csv", result
            )

            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 6", sheet)
            self.assertIn("Median assignments per labeler: 3.00", sheet)
            self.assertIn("Median assignments per batch: 2.00", sheet)
            self.assertIn("NIST/SEMATECH e-Handbook 1.3.5.1", sheet)

            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-2], "median_all_assignments_per_labeler")
            self.assertEqual(rows[0][-1], "median_all_assignments_per_batch")
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[-2] for r in rows[1:]], ["3.00"] * 6)
            self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

            make_assigned5321(store, "Delta5321", omar["id"], 4)
            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 10", sheet)
            self.assertIn("Median assignments per batch: 2.50", sheet)
            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined(self) -> None:
        self.assertIsNone(median_all_assignments_per_batch([]))
        day = HttpDay()
        try:
            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per batch: undefined", sheet)
            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][-1], "median_all_assignments_per_batch")
        finally:
            day.close()

    def test_helper_exact_fraction(self) -> None:
        self.assertEqual(
            median_all_assignments_per_batch([assignment_row(1)] * 5),
            Fraction(5),
        )
        rows = (
            [assignment_row(1)] * 7
            + [assignment_row(2)]
            + [assignment_row(3)] * 7
            + [assignment_row(4)] * 12
        )
        self.assertEqual(median_all_assignments_per_batch(rows), Fraction(7))
        self.assertEqual(
            median_all_assignments_per_batch(
                [assignment_row(1)] * 3 + [assignment_row(2)] * 4
            ),
            Fraction(7, 2),
        )


if __name__ == "__main__":
    unittest.main()
