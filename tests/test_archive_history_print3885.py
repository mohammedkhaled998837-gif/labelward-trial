"""Printable archive decisions register sheet and CSV.

Hand-calculated first: 4 tasks, Sara and Omar agree positive on
3, t-3 excluded, so final 3 + excluded 1 = 4, unfinished 0 and
the batch is finished. Archive by "=Lead <3885>" with reason
"=delivered <3885>", restore by Mona3885 with reason "client
follow-up", archive again by Omar3885 with reason "filed
again". The register carries archive decisions 3 = archived 2 +
restored 1, newest first: Omar3885, Mona3885, =Lead <3885>,
details "archived finished batch: filed again", "restored
archived batch: client follow-up", "archived finished batch:
=delivered <3885>". The companion batch was never archived: 0
named empty, CSV header only. Both read the same list_events
rows as the batch screen's event log, filtered to
batch-archived / batch-restored.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-0,one\nt-1,two\nt-2,three\nt-3,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ArchiveHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Archive main")
        self.companion = make_batch(self.store, "Archive companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] != "t-3":
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(self.main)
        self.store.exclude_item(items[3]["id"], "duplicate", "QA lead")
        state = self.store.batch_archive_state(self.main)
        self.assertEqual(
            (state["tasks"], state["final"], state["excluded"], state["unfinished"]),
            (4, 3, 1, 0),
        )
        self.store.archive_batch(self.main, "=Lead <3885>", "=delivered <3885>")
        self.store.restore_batch(self.main, "Mona3885", "client follow-up")
        self.store.archive_batch(self.main, "Omar3885", "filed again")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] in ("batch-archived", "batch-restored")
        ]
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["actor"], "Omar3885")
        self.assertEqual(events[0]["detail"], "archived finished batch: filed again")
        self.assertEqual(events[1]["actor"], "Mona3885")
        self.assertEqual(
            events[1]["detail"], "restored archived batch: client follow-up"
        )
        self.assertEqual(events[2]["actor"], "=Lead <3885>")

        status, page = day.get(f"/batch/{self.main}/archive")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/archive-history/print", page)
        self.assertIn(f"/batch/{self.main}/archive-history.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable archive decisions", sheet)
        self.assertIn("Archive decisions 3", sheet)
        self.assertIn("archived 2", sheet)
        self.assertIn("restored 1", sheet)
        self.assertIn("archived finished batch: filed again", sheet)
        self.assertIn("restored archived batch: client follow-up", sheet)
        self.assertIn("=Lead &lt;3885&gt;", sheet)
        self.assertIn("=delivered &lt;3885&gt;", sheet)
        self.assertLess(sheet.index("Omar3885"), sheet.index("Mona3885"))
        self.assertLess(sheet.index("Mona3885"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/archive-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "decision",
                "detail",
                "by",
                "when",
                "median_archive_history_decisions_per_actor",
            ],
        )
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(rows[1][0], "archived")
        self.assertEqual(rows[1][1], "archived finished batch: filed again")
        self.assertEqual(rows[1][2], "Omar3885")
        self.assertEqual(rows[2][0], "restored")
        self.assertEqual(rows[2][2], "Mona3885")
        self.assertEqual(rows[3][0], "archived")
        self.assertEqual(rows[3][1], "archived finished batch: =delivered <3885>")
        self.assertEqual(rows[3][2], "'=Lead <3885>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Archive decisions 0", sheet)
        self.assertIn("No archive decision has been recorded", sheet)
        status, raw = day.get(f"/batch/{self.companion}/archive-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [
                [
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_archive_history_decisions_per_actor",
                ]
            ],
        )
        for path in (
            "/batch/999999/archive-history/print",
            "/batch/999999/archive-history.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
