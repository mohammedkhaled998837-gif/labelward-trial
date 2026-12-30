"""Printable reassigned assignments register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar,
5 assignments (Sara t-1/t-2/t-4 primary, Omar t-1 overlap and
t-3 primary), Mona unassigned. Reassigning Sara's pending t-2 to
Mona (actor recorded) and then Omar's pending t-3 to Sara (no
actor) leaves Reassigned assignments 2, newest first: "task t-3:
Omar -> =Sara <3820>" (actor not recorded) before "task t-2:
=Sara <3820> -> Mona" (actor =Lead <3820>). The companion batch
reassigned nothing: 0 named empty, CSV header only. One named actor
with one reassignment gives median 1.00 on both CSV rows. Both read the
same list_events rows as the batch screen's event log, filtered
to assignment_reassigned.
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


class ReassignedAssignmentsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Reassigned main")
        self.companion = make_batch(self.store, "Reassigned companion")
        sara, _ = self.store.add_labeler("=Sara <3820>")
        omar, _ = self.store.add_labeler("Omar")
        mona, _ = self.store.add_labeler("Mona")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        for labeler, task, new_id, actor in (
            (sara, "t-2", mona["id"], "=Lead <3820>"),
            (omar, "t-3", sara["id"], None),
        ):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] == task:
                    self.store.reassign_assignment(
                        assignment["id"], new_id, actor=actor
                    )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "assignment_reassigned"
        ]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["detail"], "task t-3: Omar -> =Sara <3820>")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/reassigned-assignments/print", page)
        self.assertIn(f"/batch/{self.main}/reassigned-assignments.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/reassigned-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable reassigned assignments", sheet)
        self.assertIn("Reassigned assignments 2", sheet)
        self.assertIn("task t-3: Omar -&gt; =Sara &lt;3820&gt;", sheet)
        self.assertIn("task t-2: =Sara &lt;3820&gt; -&gt; Mona", sheet)
        self.assertIn("=Lead &lt;3820&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertLess(sheet.index("task t-3:"), sheet.index("task t-2:"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/reassigned-assignments.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "detail",
                "reassigned_by",
                "when",
                "median_reassigned_assignments_per_actor",
            ],
        )
        self.assertEqual([row[-1] for row in rows[1:]], ["1.00", "1.00"])
        self.assertEqual(len(rows), 1 + 2)
        self.assertEqual(rows[1][0], "task t-3: Omar -> =Sara <3820>")
        self.assertEqual(rows[2][0], "task t-2: =Sara <3820> -> Mona")
        self.assertEqual(rows[1][1], "not recorded")
        self.assertEqual(rows[2][1], "'=Lead <3820>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/reassigned-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Reassigned assignments 0", sheet)
        self.assertIn("No assignment has been reassigned", sheet)
        status, raw = day.get(f"/batch/{self.companion}/reassigned-assignments.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/reassigned-assignments/print",
            "/batch/999999/reassigned-assignments.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
