"""Median labeler completion beside overall workload completion.

Hand-calculated first (sheet 4688):
- Sara 5 of 6 = 83.3333%, Omar 1 of 2 = 50.0000%, and Karl
  1 of 4 = 25.0000%; Mona has no assignments and stays out of
  the median. The median labeler completion is the middle
  value, 50.0000% over 3 labelers, while pooled completion is
  (5 + 1 + 1) / (6 + 2 + 4) = 7 / 12 = 58.3333%.
- Sara and Omar alone give median (83.3333 + 50.0000) / 2 =
  66.6667% over 2 labelers and pooled 6 / 8 = 75.0000%.
- Nobody assigned: pooled and median are undefined, never 0,
  over 0 labelers. No completion target is applied.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_batches_labelers import LabelerRow
from labelward.workload import workload_csv, workload_report
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class WorkloadMedianCompletionUnitTest(unittest.TestCase):
    def test_median_beside_pooled_and_undefined(self) -> None:
        report = workload_report(
            "2027-01-01",
            "2027-01-31",
            ["Sara", "Omar", "Karl", "Mona"],
            [
                ("Sara", "batch-a", "submitted", 5),
                ("Sara", "batch-a", "pending", 1),
                ("Omar", "batch-b", "submitted", 1),
                ("Omar", "batch-b", "pending", 1),
                ("Karl", "batch-c", "submitted", 1),
                ("Karl", "batch-c", "rework", 3),
            ],
        )
        self.assertEqual(report["assigned"], 12)
        self.assertEqual(report["completed"], 7)
        self.assertEqual(f"{report['completion_percent']:.4f}", "58.3333")
        self.assertEqual(
            f"{report['median_labeler_completion_percent']:.4f}", "50.0000"
        )
        self.assertEqual(report["median_labeler_completion_labelers"], 3)

        rows = list(csv.DictReader(io.StringIO(workload_csv(report))))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["overall_completion_percent"], "58.3333")
            self.assertEqual(row["median_labeler_completion_percent"], "50.0000")
            self.assertEqual(row["median_labeler_completion_labelers"], "3")

        even = workload_report(
            "2027-01-01",
            "2027-01-31",
            ["Sara", "Omar", "Mona"],
            [
                ("Sara", "batch-a", "submitted", 5),
                ("Sara", "batch-a", "pending", 1),
                ("Omar", "batch-b", "submitted", 1),
                ("Omar", "batch-b", "pending", 1),
            ],
        )
        self.assertEqual(f"{even['completion_percent']:.4f}", "75.0000")
        self.assertEqual(f"{even['median_labeler_completion_percent']:.4f}", "66.6667")
        self.assertEqual(even["median_labeler_completion_labelers"], 2)

        empty = workload_report("2027-01-01", "2027-01-31", ["Sara", "Mona"], [])
        self.assertIsNone(empty["completion_percent"])
        self.assertIsNone(empty["median_labeler_completion_percent"])
        self.assertEqual(empty["median_labeler_completion_labelers"], 0)
        empty_rows = list(csv.DictReader(io.StringIO(workload_csv(empty))))
        for row in empty_rows:
            self.assertEqual(row["overall_completion_percent"], "undefined")
            self.assertEqual(row["median_labeler_completion_percent"], "undefined")
            self.assertEqual(row["median_labeler_completion_labelers"], "0")


class WorkloadMedianCompletionScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("Mona")
        self._batch("batch-a", 6, sara, 5)
        self._batch("batch-b", 2, omar, 1)

    def _batch(self, name: str, tasks: int, labeler: LabelerRow, done: int) -> None:
        lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        mine = [
            assignment
            for assignment in self.store.assignments_for_labeler(labeler["id"])
            if assignment["batch_id"] == batch_id
        ]
        for assignment in mine[:done]:
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET created_at = ? WHERE batch_id = ?",
                ("2027-01-10T09:00:00+00:00", batch_id),
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_and_csv_same_median(self) -> None:
        for path in (
            "/workload?from=2027-01-01&to=2027-01-31",
            "/workload/print?from=2027-01-01&to=2027-01-31",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            for text in (
                "overall completion 75.0000%",
                "median labeler completion 66.6667%",
                "over 2 labeler(s) with assignments",
            ):
                self.assertIn(text, page)

        status, raw, _ = self.day.request(
            "GET", "/workload.csv?from=2027-01-01&to=2027-01-31"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["overall_completion_percent"], "75.0000")
            self.assertEqual(row["median_labeler_completion_percent"], "66.6667")
            self.assertEqual(row["median_labeler_completion_labelers"], "2")


if __name__ == "__main__":
    unittest.main()
