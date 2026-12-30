"""Median accepted singles per acceptor across batches.

Hand-calculated first: Alpha5297 accepts 3 currently accepted
singles across two batches, Beta5297 1, and Gamma5297 2, so the
counts per named acceptor are 3, 1, 2, sorted 1/2/3, and the
median is 2.00 beside Accepted singles 6. Adding Delta5297 with
4 makes the counts 1/2/3/4 and the even median (2+3)/2 = 2.50
beside Accepted singles 10. An acceptor with no accepted single
in the register is not invented as a zero; with none at all the
median is undefined and the CSV is header only, never zero.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.all_accepted_singles_print import (
    median_all_accepted_singles_per_acceptor,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, tasks: int) -> int:
    lines = "\n".join(f"t-{i},text {i}" for i in range(1, tasks + 1))
    result = parse_csv(f"id,text\n{lines}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllAcceptedSinglesMedian5297Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def accept_all(self, name: str, tasks: int, labeler: str, acceptor: str) -> None:
        batch = make_batch(self.store, name, tasks)
        person, _ = self.store.add_labeler(labeler)
        self.store.assign_batch(batch, [person["id"]], 0)
        for assignment in self.store.assignments_for_labeler(person["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        accepted = self.store.accept_all_singles(batch, acceptor, "Checked.")
        self.assertEqual(len(accepted), tasks)

    def test_median_beside_register_and_csv(self) -> None:
        day = self.day
        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median accepted singles per acceptor across batches: undefined",
            sheet,
        )
        status, raw = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "task",
                    "final",
                    "labeled_by",
                    "accepted_by",
                    "why",
                    "when",
                    "median_accepted_singles_per_batch",
                    "median_all_accepted_singles_per_acceptor",
                ]
            ],
        )
        self.assertIsNone(median_all_accepted_singles_per_acceptor([]))

        self.accept_all("One5297", 2, "Sara5297", "Alpha5297")
        self.accept_all("Two5297", 1, "Omar5297", "Alpha5297")
        self.accept_all("Three5297", 1, "Mona5297", "Beta5297")
        self.accept_all("Four5297", 2, "Karim5297", "Gamma5297")
        make_batch(self.store, "Quiet5297", 2)

        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 6", sheet)
        self.assertIn(
            "Median accepted singles per acceptor across batches: 2.00",
            sheet,
        )
        self.assertNotIn("Quiet5297", sheet)
        status, raw = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-1], "median_all_accepted_singles_per_acceptor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self.accept_all("Five5297", 4, "Layla5297", "Delta5297")
        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 10", sheet)
        self.assertIn(
            "Median accepted singles per acceptor across batches: 2.50",
            sheet,
        )
        status, raw = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
