"""Assigned vs completed workload per labeler, across batches.

Hand-calculated first (sheet 2999), range 2027-01-01..2027-01-31
(assignment creation dates seeded to stand for the days the lead
assigned the work):
- Sara: batch A 4 assigned, 3 submitted; batch C 2 assigned,
  2 submitted. Total 6 assigned, 5 completed = 83.3333%, 1 pending.
- Omar: batch B 2 assigned, 1 submitted = 50.0000%, 1 pending.
- =Mona: no assignments in range; percent undefined, never 0.
- One Sara assignment in batch D dated 2026-12-01 is before the
  range and stays out of every count.
No range declared: screen asks, CSV refuses; reversed range and
a non-date are refused by name.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_batches_labelers import LabelerRow
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class WorkloadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("=Mona")
        self._batch("batch-a", 4, self.sara, 3, "2027-01-05")
        self._batch("batch-b", 2, self.omar, 1, "2027-01-06")
        self._batch("batch-c", 2, self.sara, 2, "2027-01-20")
        self._batch("batch-d", 1, self.sara, 1, "2026-12-01")

    def _batch(
        self, name: str, tasks: int, labeler: LabelerRow, done: int, when: str
    ) -> None:
        lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        mine = [
            a
            for a in self.store.assignments_for_labeler(labeler["id"])
            if a["batch_id"] == batch_id
        ]
        self.assertEqual(len(mine), tasks)
        for assignment in mine[:done]:
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET created_at = ? WHERE batch_id = ?",
                (f"{when}T09:00:00+00:00", batch_id),
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_counts_screen_and_csv(self) -> None:
        store, day = self.store, self.day
        report = store.labeler_workload("2027-01-01", "2027-01-31")
        rows = {r["labeler"]: r for r in report["rows"]}
        self.assertEqual(rows["Sara"]["assigned"], 6)
        self.assertEqual(rows["Sara"]["completed"], 5)
        self.assertEqual(rows["Sara"]["pending"], 1)
        self.assertEqual(f"{rows['Sara']['completion_percent']:.4f}", "83.3333")
        self.assertEqual(rows["Omar"]["assigned"], 2)
        self.assertEqual(rows["Omar"]["completed"], 1)
        self.assertEqual(f"{rows['Omar']['completion_percent']:.4f}", "50.0000")
        self.assertEqual(rows["=Mona"]["assigned"], 0)
        self.assertIsNone(rows["=Mona"]["completion_percent"])
        sara_batches = {b["batch"]: b for b in rows["Sara"]["batches"]}
        self.assertEqual(sara_batches["batch-a"]["assigned"], 4)
        self.assertEqual(sara_batches["batch-a"]["completed"], 3)
        self.assertEqual(sara_batches["batch-c"]["completed"], 2)
        self.assertNotIn("batch-d", sara_batches)
        self.assertEqual(report["assigned"], 8)
        self.assertEqual(report["completed"], 6)

        status, page = day.get("/workload?from=2027-01-01&to=2027-01-31")
        self.assertEqual(status, 200)
        for text in ("Sara", "83.3333", "Omar", "50.0000", "undefined", "batch-a"):
            self.assertIn(text, page)

        status, raw, _ = day.request(
            "GET", "/workload.csv?from=2027-01-01&to=2027-01-31"
        )
        self.assertEqual(status, 200)
        rows_csv = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(
            rows_csv[0],
            [
                "from",
                "to",
                "labeler",
                "batch",
                "assigned",
                "completed",
                "pending",
                "rework",
                "cancelled",
                "completion_percent",
                "overall_completion_percent",
                "median_labeler_completion_percent",
                "median_labeler_completion_labelers",
            ],
        )
        self.assertIn(
            [
                "2027-01-01",
                "2027-01-31",
                "Sara",
                "all batches",
                "6",
                "5",
                "1",
                "0",
                "0",
                "83.3333",
                "75.0000",
                "66.6667",
                "2",
            ],
            rows_csv,
        )
        self.assertIn(
            [
                "2027-01-01",
                "2027-01-31",
                "'=Mona",
                "all batches",
                "0",
                "0",
                "0",
                "0",
                "0",
                "undefined",
                "75.0000",
                "66.6667",
                "2",
            ],
            rows_csv,
        )

    def test_range_must_be_declared_and_valid(self) -> None:
        status, page = self.day.get("/workload")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        self.assertNotIn("83.3333", page)
        status, raw, _ = self.day.request("GET", "/workload.csv")
        self.assertEqual(status, 400)
        self.assertIn("declare", raw.decode())
        with self.assertRaises(StoreError) as ctx:
            self.store.labeler_workload("2027-01-31", "2027-01-01")
        self.assertIn("before", str(ctx.exception))
        with self.assertRaises(StoreError):
            self.store.labeler_workload("soon", "2027-01-01")
        status, raw, _ = self.day.request(
            "GET", "/workload.csv?from=2027-01-31&to=2027-01-01"
        )
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
