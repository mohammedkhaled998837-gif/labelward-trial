"""Median blocking disagreements per batch in the all-batches
adjudication aging register, beside the blocking count on the
printable sheet and every CSV row.

Hand-calculated first: Alpha5343 has 3 blocking disagreements,
Beta5343 1 and Gamma5343 2, and Quiet5343 none; counts sorted
1/2/3, so the median is 2.00 beside Blocking 6 and Batches 3.
Adding Delta5343 with 4 blocking disagreements makes counts
1/2/3/4, median (2+3)/2 = 2.50 beside Blocking 10. Empty is
undefined, CSV header only, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_adjudication_aging_print import (
    median_all_blocking_per_batch,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, count: int) -> int:
    lines = "\n".join(f"t-{i},task {i}" for i in range(1, count + 1))
    result = parse_csv(f"id,text\n{lines}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllAgingMedianBlocking5343Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def disagree(self, batch_id: int, tag: str) -> None:
        first_row, _ = self.store.add_labeler(f"First{tag}")
        second_row, _ = self.store.add_labeler(f"Second{tag}")
        items = self.store.list_items(batch_id)
        self.store.assign_batch(
            batch_id, [first_row["id"], second_row["id"]], len(items)
        )
        for labeler, label in ((first_row, "positive"), (second_row, "negative")):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(assignment["id"], [{"label": label}])

    def test_median_blocking_per_batch(self) -> None:
        status, sheet = self.day.get("/all-adjudication-aging/print?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Blocking 0", sheet)
        self.assertIn("Median blocking disagreements per batch: undefined", sheet)
        status, raw = self.day.get("/all-adjudication-aging.csv?as_of=2027-01-04")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 22)
        self.assertEqual(rows[0][-1], "median_all_blocking_per_batch")

        alpha = make_batch(self.store, "Alpha5343", 3)
        beta = make_batch(self.store, "Beta5343", 1)
        gamma = make_batch(self.store, "Gamma5343", 2)
        make_batch(self.store, "Quiet5343", 1)
        self.disagree(alpha, "Alpha5343")
        self.disagree(beta, "Beta5343")
        self.disagree(gamma, "Gamma5343")

        status, sheet = self.day.get("/all-adjudication-aging/print?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Blocking 6", sheet)
        self.assertIn("Batches 3", sheet)
        self.assertIn("Median blocking disagreements per batch: 2.00", sheet)
        self.assertNotIn("Quiet5343", sheet)
        status, raw = self.day.get("/all-adjudication-aging.csv?as_of=2027-01-04")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(rows[0][-1], "median_all_blocking_per_batch")
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        delta = make_batch(self.store, "Delta5343", 4)
        self.disagree(delta, "Delta5343")
        status, sheet = self.day.get("/all-adjudication-aging/print?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Blocking 10", sheet)
        self.assertIn("Median blocking disagreements per batch: 2.50", sheet)
        status, raw = self.day.get("/all-adjudication-aging.csv?as_of=2027-01-04")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_counts_by_named_batch(self) -> None:
        entries = [("A", None)] * 3 + [("B", None)] + [("C", None)] * 2
        self.assertEqual(median_all_blocking_per_batch(entries), Fraction(2))
        self.assertEqual(
            median_all_blocking_per_batch(entries + [("D", None)] * 4),
            Fraction(5, 2),
        )
        self.assertIsNone(median_all_blocking_per_batch([]))


if __name__ == "__main__":
    unittest.main()
