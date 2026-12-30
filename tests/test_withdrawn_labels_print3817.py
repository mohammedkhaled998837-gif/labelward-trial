"""Printable withdrawn labels register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 1 between Sara and Omar,
5 assignments (Sara t-1/t-2/t-4 primary, Omar t-1 overlap and
t-3 primary). Sara submits t-1 positive and Omar submits t-3
negative; withdrawing Sara's t-1 by =Lead <3817> and then Omar's
t-3 with no actor leaves Withdrawn labels 2, newest first: "task
t-3 withdrawn by Omar" (actor not recorded) before "task t-1
withdrawn by =Sara <3817>" (actor =Lead <3817>). The companion
batch withdrew nothing: 0 named empty, CSV header only. Both read
the same list_events rows as the batch screen's event log,
filtered to label_withdrawn.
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


class WithdrawnLabelsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Withdrawn main")
        self.companion = make_batch(self.store, "Withdrawn companion")
        sara, _ = self.store.add_labeler("=Sara <3817>")
        omar, _ = self.store.add_labeler("Omar")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 5)
        by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    by_key[(assignment["external_id"], labeler["name"])] = assignment
        for key, label in (
            (("t-1", "=Sara <3817>"), "positive"),
            (("t-3", "Omar"), "negative"),
        ):
            self.store.submit(
                by_key[key]["id"],
                [{"label": label, "bbox": None, "coord": None}],
            )
        self.assertTrue(
            self.store.withdraw_label(
                by_key[("t-1", "=Sara <3817>")]["id"], "=Lead <3817>"
            )
        )
        self.assertTrue(self.store.withdraw_label(by_key[("t-3", "Omar")]["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "label_withdrawn"
        ]
        self.assertEqual(len(events), 2)
        self.assertTrue(events[0]["detail"].startswith("task t-3 withdrawn by Omar"))

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/withdrawn-labels/print", page)
        self.assertIn(f"/batch/{self.main}/withdrawn-labels.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable withdrawn labels", sheet)
        self.assertIn("Withdrawn labels 2", sheet)
        self.assertIn("task t-3 withdrawn by Omar", sheet)
        self.assertIn("task t-1 withdrawn by =Sara &lt;3817&gt;", sheet)
        self.assertIn("=Lead &lt;3817&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertLess(
            sheet.index("task t-3 withdrawn"),
            sheet.index("task t-1 withdrawn"),
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "withdrawn_by", "when", "median_withdrawn_labels_per_actor"],
        )
        self.assertEqual([r[3] for r in rows[1:]], ["1.00", "1.00"])
        self.assertEqual(len(rows), 1 + 2)
        self.assertTrue(rows[1][0].startswith("task t-3 withdrawn by Omar"))
        self.assertTrue(rows[2][0].startswith("task t-1 withdrawn by =Sara <3817>"))
        self.assertEqual([r[1] for r in rows[1:]], ["not recorded", "'=Lead <3817>"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Withdrawn labels 0", sheet)
        self.assertIn("No label has been withdrawn", sheet)
        status, raw = day.get(f"/batch/{self.companion}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/withdrawn-labels/print",
            "/batch/999999/withdrawn-labels.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
