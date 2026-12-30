"""Median open assignments per batch on one labeler's queue.

Hand-calculated first: Sara5394's queue holds four batches.
Alpha5394 has 3 pending assignments (open 3), Beta5394 has 2
assignments with 1 submitted (open 1), Gamma5394 has 2 pending
(open 2), and Quiet5394 has 1 submitted and none open (open 0,
a recorded zero because the batch is in her queue). Open counts
3/1/2/0 sort to 0/1/2/3, so the median is (1+2)/2 = 1.50 beside
Open 6 and Assignments 8, on the queue screen, the printable
queue sheet, and every queue CSV row. Adding Delta5394 with 4
pending makes the counts 0/1/2/3/4, median 2.00 beside Open 10.
A labeler with nothing assigned has no batch in the queue, so
the median is undefined, never 0, and the CSV is header only
with exactly seven columns, the median last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.labeler_queue_print import (
    median_open_assignments_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QueueOpenMedianBatch5394Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5394")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, tasks: int) -> int:
        lines = "".join(f"{name}-{i},task {i}\n" for i in range(tasks))
        result = parse_csv(f"id,text\n{lines}", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [self.sara["id"]], 0)
        return batch_id

    def _submit_one(self, batch_name: str) -> None:
        for assignment in self.store.assignments_for_labeler(self.sara["id"]):
            if assignment["batch_name"] == batch_name:
                self.store.submit(assignment["id"], [{"label": "positive"}])
                return
        raise AssertionError(batch_name)

    def test_median_open_per_batch_screen_print_csv(self) -> None:
        self._batch("Alpha5394", 3)
        self._batch("Beta5394", 2)
        self._batch("Gamma5394", 2)
        self._batch("Quiet5394", 1)
        self._submit_one("Beta5394")
        self._submit_one("Quiet5394")

        queue = self.store.assignments_for_labeler(self.sara["id"])
        self.assertEqual(median_open_assignments_per_batch(queue), Fraction(3, 2))
        status, page = self.day.get(f"/labeler/{self.sara['id']}")
        self.assertEqual(status, 200)
        self.assertIn("Median open assignments per batch: 1.50", page)
        status, sheet = self.day.get(f"/labeler/{self.sara['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Assignments 8", sheet)
        self.assertIn("Open 6", sheet)
        self.assertIn("Median open assignments per batch: 1.50", sheet)
        status, raw = self.day.get(f"/labeler/{self.sara['id']}/queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "assignment",
                "batch",
                "task",
                "content",
                "kind",
                "status",
                "median_open_assignments_per_batch",
            ],
        )
        self.assertEqual(len(rows), 9)
        self.assertEqual({row[6] for row in rows[1:]}, {"1.50"})

        self._batch("Delta5394", 4)
        queue = self.store.assignments_for_labeler(self.sara["id"])
        self.assertEqual(median_open_assignments_per_batch(queue), Fraction(2))
        status, sheet = self.day.get(f"/labeler/{self.sara['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Open 10", sheet)
        self.assertIn("Median open assignments per batch: 2.00", sheet)
        status, raw = self.day.get(f"/labeler/{self.sara['id']}/queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 13)
        self.assertEqual({row[6] for row in rows[1:]}, {"2.00"})

    def test_empty_queue_undefined_header_only(self) -> None:
        idle, _ = self.store.add_labeler("Idle5394")
        self.assertIsNone(median_open_assignments_per_batch([]))
        status, sheet = self.day.get(f"/labeler/{idle['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Median open assignments per batch: undefined", sheet)
        status, raw = self.day.get(f"/labeler/{idle['id']}/queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 7)
        self.assertEqual(rows[0][-1], "median_open_assignments_per_batch")


if __name__ == "__main__":
    unittest.main()
