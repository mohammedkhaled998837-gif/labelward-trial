"""Printable batch assignment register sheet and CSV.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar
(t-1 double-labeled). Assignments 5 = primary 4 + overlap 1,
labelers 2, tasks 4: Sara t-1/t-2/t-4 primary, Omar t-1 overlap
and t-3 primary. Sara submits t-1, Omar submits t-3, so submitted
2 and pending 3. The register lists every assignment in task
order with kind and status and no answer. The companion batch is
unassigned: 0 named empty, CSV header only.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class BatchAssignmentsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Assign main")
        self.companion = make_batch(self.store, "Assign companion")
        sara, _ = self.store.add_labeler("=Sara <3782>")
        omar, _ = self.store.add_labeler("Omar")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        self.assertEqual(outcome["overlap_items"], ["t-1"])
        for labeler, task in ((sara, "t-1"), (omar, "t-3")):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] == task:
                    self.store.submit(assignment["id"], [{"label": "positive"}])

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_task_by_task(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/assignments/print", page)
        self.assertIn(f"/batch/{self.main}/assignments.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch assignments", sheet)
        for text in (
            "Assign main",
            "Assignments 5",
            "Labelers 2",
            "Tasks 4",
            "primary 4",
            "overlap 1",
            "submitted 2",
            "pending 3",
            "=Sara &lt;3782&gt;",
            "Omar",
            "t-1",
            "t-4",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("positive", sheet)

        status, raw = day.get(f"/batch/{self.main}/assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "task",
                "labeler",
                "kind",
                "status",
                "instruction_version",
                "created",
                "median_batch_assignments_per_labeler",
                "median_batch_assignments_per_task",
            ],
        )
        # Sara holds 3, Omar holds 2: median (2+3)/2 = 2.50 by hand.
        self.assertEqual([r[-2] for r in rows[1:]], ["2.50"] * 5)
        # Task counts 2/1/1/1: median (1+1)/2 = 1.00 by hand.
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 5)
        self.assertEqual(len(rows), 1 + 5)
        self.assertEqual(
            [(r[0], r[2], r[3]) for r in rows[1:]],
            [
                ("t-1", "primary", "submitted"),
                ("t-1", "overlap", "pending"),
                ("t-2", "primary", "pending"),
                ("t-3", "primary", "submitted"),
                ("t-4", "primary", "pending"),
            ],
        )
        self.assertIn("'=Sara <3782>", [r[1] for r in rows[1:]])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Assignments 0", sheet)
        self.assertIn("No assignments yet", sheet)
        status, raw = day.get(f"/batch/{self.companion}/assignments.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        header = list(csv.reader(io.StringIO(raw)))[0]
        self.assertEqual(len(header), 8)
        self.assertEqual(header[-2], "median_batch_assignments_per_labeler")
        self.assertEqual(header[-1], "median_batch_assignments_per_task")
        for path in (
            "/batch/999999/assignments/print",
            "/batch/999999/assignments.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
