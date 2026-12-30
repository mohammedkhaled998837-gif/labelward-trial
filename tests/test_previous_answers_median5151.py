"""Median previous answers per labeler beside the register.

Hand first: Alpha5151 replaces an answer 3 times, Beta5151
once, Gamma5151 twice, and Quiet5151 replaces nothing and stays
outside; sorted 1/2/3 median 2.00 beside Previous answers 6.
Delta5151 then replaces 4 times: sorted 1/2/3/4 median
(2+3)/2 = 2.50 beside Previous answers 10. A batch with no
previous answer is undefined, its CSV header only with the new
column last.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.previous_answers_print import (
    median_previous_answers_per_labeler,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class PreviousAnswersMedian5151Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv(
            "id,text\nt-0,one\nt-1,two\nt-2,three\nt-3,four\nt-4,five\n",
            LABELS,
        )
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Previous median5151", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.assignments = {}
        labeler_ids = []
        for name in (
            "Alpha5151",
            "Beta5151",
            "Gamma5151",
            "Delta5151",
            "Quiet5151",
        ):
            labeler, _ = self.store.add_labeler(name)
            labeler_ids.append(labeler["id"])
        self.store.assign_batch(self.batch_id, labeler_ids, 5)
        for labeler_id, name in zip(
            labeler_ids,
            ("Alpha5151", "Beta5151", "Gamma5151", "Delta5151", "Quiet5151"),
            strict=True,
        ):
            assigned = self.store.assignments_for_labeler(labeler_id)
            self.assertTrue(assigned, name)
            self.assignments[name] = assigned[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def replace(self, name: str, count: int) -> None:
        self.store.submit(self.assignments[name], [{"label": "positive"}])
        for step in range(count):
            label = "negative" if step % 2 == 0 else "positive"
            self.store.submit(self.assignments[name], [{"label": label}])

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_previous_answers_per_labeler([]))
        status, sheet = self.day.get(f"/batch/{self.batch_id}/previous-answers/print")
        self.assertEqual(status, 200)
        self.assertIn("Previous answers 0", sheet)
        self.assertIn("Median previous answers per labeler: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/previous-answers.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "task",
                    "labeler",
                    "previous_answer",
                    "note",
                    "submitted",
                    "replaced",
                    "median_previous_answers_per_labeler",
                ]
            ],
        )

        self.replace("Alpha5151", 3)
        self.replace("Beta5151", 1)
        self.replace("Gamma5151", 2)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/previous-answers/print")
        self.assertIn("Previous answers 6", sheet)
        self.assertIn("Median previous answers per labeler: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/previous-answers.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        self.replace("Delta5151", 4)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/previous-answers/print")
        self.assertIn("Previous answers 10", sheet)
        self.assertIn("Median previous answers per labeler: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/previous-answers.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
