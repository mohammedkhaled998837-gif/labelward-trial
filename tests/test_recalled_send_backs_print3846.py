"""Printable recalled send-backs register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar,
5 assignments (Sara t-1/t-2/t-4 primary, Omar t-1 overlap and
t-3 primary). Sara submits t-1 positive and Omar submits t-3
negative. Both are sent back (notes "fix tone" / "check
spelling"). Recalling Sara's send-back by =Lead <3846>, then
Omar's with no actor, leaves Recalled send-backs 2, newest
first: task t-3 (actor not recorded) before task t-1 (actor
=Lead <3846>), CSV header + 2, formula cell escaped. The
companion batch recalled nothing: 0 named empty, CSV header
only. Both read the same list_events rows as the batch screen's
event log, filtered to rework_recalled.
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


class RecalledSendBacksPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Recalled main")
        self.companion = make_batch(self.store, "Recalled companion")
        sara, _ = self.store.add_labeler("Sara3846")
        omar, _ = self.store.add_labeler("Omar3846")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    by_key[(assignment["external_id"], labeler["name"])] = assignment
        for key, label in (
            (("t-1", "Sara3846"), "positive"),
            (("t-3", "Omar3846"), "negative"),
        ):
            self.store.submit(
                by_key[key]["id"],
                [{"label": label, "bbox": None, "coord": None}],
            )
        self.store.request_rework(
            by_key[("t-1", "Sara3846")]["id"], "fix tone", "Lead3846"
        )
        self.store.request_rework(
            by_key[("t-3", "Omar3846")]["id"], "check spelling", "Lead3846"
        )
        self.assertTrue(
            self.store.recall_rework(by_key[("t-1", "Sara3846")]["id"], "=Lead <3846>")
        )
        self.assertTrue(self.store.recall_rework(by_key[("t-3", "Omar3846")]["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "rework_recalled"
        ]
        self.assertEqual(len(events), 2)
        self.assertIn("task t-3", events[0]["detail"] or "")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/recalled-send-backs/print", page)
        self.assertIn(f"/batch/{self.main}/recalled-send-backs.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable recalled send-backs", sheet)
        self.assertIn("Recalled send-backs 2", sheet)
        self.assertIn("task t-3 send-back recalled", sheet)
        self.assertIn("task t-1 send-back recalled", sheet)
        self.assertIn("not recorded", sheet)
        self.assertIn("=Lead &lt;3846&gt;", sheet)
        self.assertLess(sheet.index("task t-3"), sheet.index("task t-1"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "recalled_by", "when", "median_recalled_send_backs_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertIn("task t-3", rows[1][0])
        self.assertEqual(rows[1][1], "not recorded")
        self.assertEqual(rows[2][1], "'=Lead <3846>")
        self.assertEqual([row[3] for row in rows[1:]], ["1.00", "1.00"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Recalled send-backs 0", sheet)
        self.assertIn("No send-back has been recalled", sheet)
        status, raw = day.get(f"/batch/{self.companion}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            raw.strip().splitlines(),
            ["detail,recalled_by,when,median_recalled_send_backs_per_actor"],
        )
        for path in (
            "/batch/999999/recalled-send-backs/print",
            "/batch/999999/recalled-send-backs.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
