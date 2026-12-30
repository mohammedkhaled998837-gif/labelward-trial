"""Median accepted singles per acceptor beside the batch register.

Hand-calculated first: Alpha5224 accepts 3 singles, Beta5224
once and Gamma5224 twice in the same batch. Counts sorted
1/2/3, so the median is 2.00 beside Accepted singles 6, on
the printed register and every CSV row. Adding Delta5224
with 4 acceptances makes counts 1/2/3/4 and the even median
(2+3)/2 = 2.50 beside Accepted singles 10. A batch with no
accepted single is undefined, never 0, CSV header only with
the median column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.accepted_singles_print import (
    median_accepted_singles_per_acceptor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str, tasks: int) -> int:
    rows = "".join(f"t-{number},task {number}\n" for number in range(1, tasks + 1))
    result = parse_csv(f"id,text\n{rows}", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AcceptedSinglesMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Singles median main", 10)
        self.empty = make_batch(self.day, "Singles median empty", 1)
        sara, _ = self.store.add_labeler("Sara")
        self.store.assign_batch(self.main, [sara["id"]], 0)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.items = [item["id"] for item in self.store.list_items(self.main)]
        self.next_item = 0

    def tearDown(self) -> None:
        self.day.close()

    def _accept(self, acceptor: str, count: int) -> None:
        for _ in range(count):
            item_id = self.items[self.next_item]
            self.next_item += 1
            self.store.accept_single(item_id, acceptor, "Clear.")

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/accepted-singles.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Median accepted singles per acceptor: undefined", sheet)
        rows = self._csv_rows(self.empty)
        self.assertEqual(
            rows,
            [
                [
                    "task",
                    "final",
                    "labeled_by",
                    "accepted_by",
                    "why",
                    "when",
                    "median_accepted_singles_per_acceptor",
                ]
            ],
        )
        self.assertIsNone(median_accepted_singles_per_acceptor([]))

    def test_median_beside_register(self) -> None:
        self._accept("Alpha5224", 3)
        self._accept("Beta5224", 1)
        self._accept("Gamma5224", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 6", sheet)
        self.assertIn("Median accepted singles per acceptor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_accepted_singles_per_acceptor")
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        self._accept("Delta5224", 4)
        status, sheet = self.day.get(f"/batch/{self.main}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 10", sheet)
        self.assertIn("Median accepted singles per acceptor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 10)

        tasks = self.store.quality(self.main)["single_labeled_tasks"]
        self.assertEqual(median_accepted_singles_per_acceptor(tasks), Fraction(5, 2))


if __name__ == "__main__":
    unittest.main()
