"""Printable removed assignments register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar,
5 assignments (Sara t-1/t-2/t-4 primary, Omar t-1 overlap and
t-3 primary). Removing Sara's pending t-2 and then Omar's pending
t-3 leaves Removed assignments 2, newest first: "task t-3
unassigned from Omar" before "task t-2 unassigned from
=Sara <3801>", actor not recorded (the removal event records no
actor). The companion batch removed nothing: 0 named empty, CSV
header only. Both read the same list_events rows as the batch
screen's event log, filtered to assignment_removed.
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


class RemovedAssignmentsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Removed main")
        self.companion = make_batch(self.store, "Removed companion")
        sara, _ = self.store.add_labeler("=Sara <3801>")
        omar, _ = self.store.add_labeler("Omar")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        for labeler, task in ((sara, "t-2"), (omar, "t-3")):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] == task:
                    self.assertTrue(self.store.remove_assignment(assignment["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "assignment_removed"
        ]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["detail"], "task t-3 unassigned from Omar")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/removed-assignments/print", page)
        self.assertIn(f"/batch/{self.main}/removed-assignments.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/removed-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable removed assignments", sheet)
        self.assertIn("Removed assignments 2", sheet)
        self.assertIn("task t-3 unassigned from Omar", sheet)
        self.assertIn("task t-2 unassigned from =Sara &lt;3801&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertLess(
            sheet.index("task t-3 unassigned"),
            sheet.index("task t-2 unassigned"),
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/removed-assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "removed_by", "when", "median_removed_assignments_per_task"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertEqual(rows[1][0], "task t-3 unassigned from Omar")
        self.assertEqual(rows[2][0], "task t-2 unassigned from =Sara <3801>")
        self.assertEqual([r[1] for r in rows[1:]], ["not recorded", "not recorded"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/removed-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Removed assignments 0", sheet)
        self.assertIn("No assignment has been removed", sheet)
        status, raw = day.get(f"/batch/{self.companion}/removed-assignments.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/removed-assignments/print",
            "/batch/999999/removed-assignments.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
