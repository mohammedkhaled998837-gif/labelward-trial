"""Printable assignments register across batches and CSV.

Hand-calculated first: Alpha4054 has 4 tasks assigned to
"=Sara <4054>" and Omar4054 with overlap 1, so 5 assignments
(primary 4 + overlap 1); Sara submits t-1 and Omar submits t-3,
so submitted 2 and pending 3 there. Beta4054 has 4 tasks assigned
to Dana4054 alone with overlap 0, so 4 primary pending.
Gamma4054 is unassigned and adds nothing. The all-batch register
therefore carries Assignments 9, Batches 2, Labelers 3, Tasks 8,
primary 8, overlap 1, submitted 2, pending 7, Alpha rows before
Beta rows, CSV header + 9, and no answer. The per-batch sheet
covers one batch each; this register names who has which task
across every batch. An empty register prints Assignments 0
named, header-only CSV.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch4054(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllAssignmentsPrint4054Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.alpha = make_batch4054(self.store, "Alpha4054")
        self.beta = make_batch4054(self.store, "Beta4054")
        make_batch4054(self.store, "Gamma4054")
        sara, _ = self.store.add_labeler("=Sara <4054>")
        omar, _ = self.store.add_labeler("Omar4054")
        dana, _ = self.store.add_labeler("Dana4054")
        outcome = self.store.assign_batch(self.alpha, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        outcome = self.store.assign_batch(self.beta, [dana["id"]], 0)
        self.assertEqual(outcome["created"], 4)
        for labeler, task in ((sara, "t-1"), (omar, "t-3")):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] == task:
                    self.store.submit(assignment["id"], [{"label": "positive"}])

    def tearDown(self) -> None:
        self.day.close()

    def test_all_batch_assignment_register(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/all-assignments/print", page)
        self.assertIn("/all-assignments.csv", page)

        status, sheet = day.get("/all-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable assignments across batches", sheet)
        for text in (
            "Assignments 9",
            "Batches 2",
            "Labelers 3",
            "Tasks 8",
            "primary 8",
            "overlap 1",
            "submitted 2",
            "pending 7",
            "Alpha4054",
            "Beta4054",
            "=Sara &lt;4054&gt;",
            "Omar4054",
            "Dana4054",
        ):
            self.assertIn(text, sheet)
        self.assertLess(sheet.index("Alpha4054"), sheet.index("Beta4054"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertNotIn("positive", sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/all-assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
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
            ],
        )
        self.assertEqual(len(rows), 1 + 9)
        # By hand: Dana4054 holds 4, Sara holds 3, Omar4054 holds
        # 2; sorted 2/3/4, so the median is 3.00 on every row.
        # Alpha4054 carries 5 assignments and Beta4054 carries 4,
        # so the per-batch median is (4+5)/2 = 4.50 on every row.
        self.assertEqual([r[-2] for r in rows[1:]], ["3.00"] * 9)
        self.assertEqual([r[-1] for r in rows[1:]], ["4.50"] * 9)
        self.assertEqual(
            [(r[0], r[1], r[3], r[4]) for r in rows[1:]],
            [
                ("Alpha4054", "t-1", "primary", "submitted"),
                ("Alpha4054", "t-1", "overlap", "pending"),
                ("Alpha4054", "t-2", "primary", "pending"),
                ("Alpha4054", "t-3", "primary", "submitted"),
                ("Alpha4054", "t-4", "primary", "pending"),
                ("Beta4054", "t-1", "primary", "pending"),
                ("Beta4054", "t-2", "primary", "pending"),
                ("Beta4054", "t-3", "primary", "pending"),
                ("Beta4054", "t-4", "primary", "pending"),
            ],
        )
        self.assertIn("'=Sara <4054>", [r[2] for r in rows[1:]])

    def test_empty_register_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/all-assignments/print")
            self.assertEqual(status, 200)
            self.assertIn("Assignments 0", sheet)
            self.assertIn("No assignments yet", sheet)
            self.assertNotIn("<form", sheet)
            status, raw = day.get("/all-assignments.csv")
            self.assertEqual(status, 200)
            self.assertEqual(
                list(csv.reader(io.StringIO(raw))),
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


if __name__ == "__main__":
    unittest.main()
