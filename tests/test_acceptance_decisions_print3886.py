"""Printable acceptance decisions register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 0 between Sara and Omar;
t-1, t-2, t-3 submitted positive, t-4 left pending. Accept t-1 by
"=Lead <3886>" with reason "=clear <3886>", accept-all by Mona3886
accepts t-2 and t-3, then undo t-1. The decisions register carries
3, newest first: t-3 and t-2 by Mona3886 before t-1 by
=Lead <3886>; the undone t-1 decision stays listed even though the
standing accepted singles no longer carry it. The companion batch
accepted nothing: 0 named empty, CSV header only. Both read the
same list_events rows as the batch screen's event log, filtered to
accepted_single.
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


class AcceptanceDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Decisions main")
        self.companion = make_batch(self.store, "Decisions companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 0)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-1", "t-2", "t-3"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.accept_single(items["t-1"]["id"], "=Lead <3886>", "=clear <3886>")
        accepted = self.store.accept_all_singles(
            self.main, "Mona3886", "Tail accepted."
        )
        self.assertEqual(accepted, ["t-2", "t-3"])
        self.assertTrue(self.store.undo_accept_single(items["t-1"]["id"], "Lead"))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "accepted_single"
        ]
        self.assertEqual(len(events), 3)
        self.assertIn("task t-3", events[0]["detail"])

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/acceptance-decisions/print", page)
        self.assertIn(f"/batch/{self.main}/acceptance-decisions.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable acceptance decisions", sheet)
        self.assertIn("Acceptance decisions 3", sheet)
        self.assertIn("task t-3", sheet)
        self.assertIn("task t-1", sheet)
        self.assertIn("=Lead &lt;3886&gt;", sheet)
        self.assertIn("=clear &lt;3886&gt;", sheet)
        self.assertLess(sheet.index("task t-3"), sheet.index("task t-2"))
        self.assertLess(sheet.index("task t-2"), sheet.index("task t-1"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "detail",
                "accepted_by",
                "when",
                "median_acceptance_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual([r[3] for r in rows[1:]], ["1.50"] * 3)
        self.assertIn("task t-3", rows[1][0])
        self.assertEqual(rows[1][1], "Mona3886")
        self.assertIn("task t-1", rows[3][0])
        self.assertEqual(rows[3][1], "'=Lead <3886>")
        self.assertIn("=clear <3886>", rows[3][0])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Acceptance decisions 0", sheet)
        self.assertIn("No single label has been accepted", sheet)
        status, raw = day.get(f"/batch/{self.companion}/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/acceptance-decisions/print",
            "/batch/999999/acceptance-decisions.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
