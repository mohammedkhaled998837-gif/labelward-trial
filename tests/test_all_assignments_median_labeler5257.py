"""Median assignments per labeler across batches, by hand first.

Alpha5257 holds 3 assignments, Beta5257 holds 1, Gamma5257
holds 2, and Quiet5257 holds none and is not invented as a
zero: sorted counts 1/2/3, so the median is 2.00 beside
Assignments 6 on the printable register and every CSV row.
Adding Delta5257 with 4 assignments makes counts 1/2/3/4, so
the even median is (2+3)/2 = 2.50 beside Assignments 10. An
empty register is undefined with a header-only CSV.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_assignments_print import (
    median_all_assignments_per_labeler,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_assigned5257(
    store: Store, batch_name: str, labeler_name: str, tasks: int
) -> None:
    lines = ["id,text"] + [f"t-{i},task {i}" for i in range(1, tasks + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        batch_name, "classification", LABELS, "csv", result
    )
    labeler, _ = store.add_labeler(labeler_name)
    outcome = store.assign_batch(int(batch_id), [labeler["id"]], 0)
    assert outcome["created"] == tasks, outcome


class AllAssignmentsMedianLabeler5257Test(unittest.TestCase):
    def test_median_assignments_per_labeler(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            make_assigned5257(store, "AlphaBatch5257", "Alpha5257", 3)
            make_assigned5257(store, "BetaBatch5257", "Beta5257", 1)
            make_assigned5257(store, "GammaBatch5257", "Gamma5257", 2)
            store.add_labeler("Quiet5257")

            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 6", sheet)
            self.assertIn("Median assignments per labeler: 2.00", sheet)
            self.assertIn("NIST/SEMATECH e-Handbook 1.3.5.1", sheet)

            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-2], "median_all_assignments_per_labeler")
            self.assertEqual(rows[0][-1], "median_all_assignments_per_batch")
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[-2] for r in rows[1:]], ["2.00"] * 6)
            self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

            make_assigned5257(store, "DeltaBatch5257", "Delta5257", 4)
            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 10", sheet)
            self.assertIn("Median assignments per labeler: 2.50", sheet)
            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[-2] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined(self) -> None:
        self.assertIsNone(median_all_assignments_per_labeler([]))
        day = HttpDay()
        try:
            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per labeler: undefined", sheet)
            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows,
                [
                    [
                        "batch",
                        "task",
                        "labeler",
                        "kind",
                        "status",
                        "instruction_version",
                        "created",
                        "median_all_assignments_per_labeler",
                        "median_all_assignments_per_batch",
                    ]
                ],
            )
        finally:
            day.close()

    def test_helper_exact_fraction(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            make_assigned5257(store, "OneBatch5257", "One5257", 1)
            make_assigned5257(store, "FourBatch5257", "Four5257", 4)
            median = median_all_assignments_per_labeler(
                store.list_all_assignments4054()
            )
            self.assertEqual(median, Fraction(5, 2))
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
