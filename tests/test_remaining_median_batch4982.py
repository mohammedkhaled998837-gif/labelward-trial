"""Median assigned remaining work per batch (sheet 4982).

Hand-calculated first: Alpha4982 remaining 5, Beta4982 remaining
0 with 4 tasks still unassigned, Gamma4982 remaining 2, and
Delta4982 remaining 9. Sorted 0/2/5/9, the median is
(2 + 5) / 2 = 3.50 beside total remaining 16. Adding
Epsilon4982 with 1 remaining makes counts 0/1/2/5/9 and the
median 2.00. No batch is undefined; assigned remaining all zero
is a true 0.00. Unassigned tasks stay separate and do not enter
the median.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_remaining_work_print import (
    median_remaining_per_batch,
    median_remaining_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class RemainingMedianBatch4982Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, count: int) -> int:
        lines = ["id,text"] + [f"t-{n},task {n}" for n in range(1, count + 1)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _labeler(self, name: str) -> int:
        labeler, _ = self.store.add_labeler(name)
        return int(labeler["id"])

    def test_median_remaining_per_batch(self) -> None:
        self.assertIsNone(median_remaining_per_batch([]))
        self.assertEqual(median_remaining_per_batch_text([]), "undefined")
        self.assertEqual(median_remaining_per_batch([0, 0]), Fraction(0))
        self.assertEqual(median_remaining_per_batch_text([0, 0]), "0.00")
        self.assertEqual(median_remaining_per_batch([5, 0, 2, 9]), Fraction(7, 2))
        self.assertEqual(median_remaining_per_batch([5, 0, 2, 9, 1]), Fraction(2))

        day = self.day
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Batches 0", sheet)
        self.assertIn("Median remaining per batch: undefined", sheet)
        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "labeler",
                    "pending",
                    "rework",
                    "remaining",
                    "batch_remaining",
                    "unassigned",
                    "open_disagreements",
                    "median_remaining_per_batch",
                    "median_all_remaining_per_labeler",
                ]
            ],
        )

        beta = self._batch("Beta4982", 4)
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per batch: 0.00", sheet)

        alpha = self._batch("Alpha4982", 6)
        gamma = self._batch("Gamma4982", 2)
        delta = self._batch("Delta4982", 9)
        lead = self._labeler("Lead4982")
        omar = self._labeler("Omar4982")
        sara = self._labeler("Sara4982")
        mona = self._labeler("Mona4982")
        self.store.assign_batch(alpha, [lead, omar], 0)
        self.store.assign_batch(gamma, [sara], 0)
        self.store.assign_batch(delta, [mona], 0)
        lead_pending = [
            a
            for a in self.store.assignments_for_labeler(lead)
            if a["status"] == "pending"
        ]
        self.assertEqual(len(lead_pending), 3)
        for assignment in lead_pending[:2]:
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.request_rework(lead_pending[0]["id"], "fix the label", "Omar4982")
        self.assertEqual(self.store.capacity_remaining(alpha)["total_remaining"], 5)
        self.assertEqual(self.store.capacity_remaining(beta)["total_remaining"], 0)
        self.assertEqual(self.store.capacity_remaining(gamma)["total_remaining"], 2)
        self.assertEqual(self.store.capacity_remaining(delta)["total_remaining"], 9)

        status, page = day.get(f"/batch/{alpha}/capacity")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per batch: 3.50", page)

        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Batches 4 · Remaining 16 = Pending 15 + Rework 1 · "
            "Unassigned 4 · Open disagreements 0",
            sheet,
        )
        self.assertIn("Median remaining per batch: 3.50", sheet)

        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-2], "median_remaining_per_batch")
        self.assertEqual(rows[0][-1], "median_all_remaining_per_labeler")
        self.assertEqual(len(rows), 1 + 5)
        self.assertEqual({row[-2] for row in rows[1:]}, {"3.50"})
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.50"})
        self.assertEqual(
            {row[0]: row[5] for row in rows[1:]},
            {
                "Alpha4982": "5",
                "Beta4982": "0",
                "Gamma4982": "2",
                "Delta4982": "9",
            },
        )

        epsilon = self._batch("Epsilon4982", 1)
        karl = self._labeler("Karl4982")
        self.store.assign_batch(epsilon, [karl], 0)

        status, page = day.get(f"/batch/{alpha}/capacity")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per batch: 2.00", page)
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Median remaining per batch: 2.00", sheet)
        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual({row[-2] for row in rows[1:]}, {"2.00"})
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})


if __name__ == "__main__":
    unittest.main()
