"""Printable undone acceptances register sheet and CSV per batch.

Hand-calculated first: 4 tasks, overlap 0 between Sara and Omar;
t-1, t-2, t-3 submitted positive, t-4 left pending. Accept t-1 by
Lead, accept-all by Mona accepts t-2 and t-3. Undo t-1 by
"=Lead <3833>", then undo t-3 with no actor. The register carries
undone acceptances 2, newest first: "task t-3" (actor not
recorded) before "task t-1" (actor =Lead <3833>). The companion
batch undid nothing: 0 named empty, CSV header only. Both read
the same list_events rows as the batch screen's event log,
filtered to accept_single_undone.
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


class UndoneAcceptancesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Undone main")
        self.companion = make_batch(self.store, "Undone companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 0)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-1", "t-2", "t-3"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.accept_single(items["t-1"]["id"], "Lead", "Clear.")
        accepted = self.store.accept_all_singles(self.main, "Mona", "Tail accepted.")
        self.assertEqual(accepted, ["t-2", "t-3"])
        self.assertTrue(
            self.store.undo_accept_single(items["t-1"]["id"], "=Lead <3833>")
        )
        self.assertTrue(self.store.undo_accept_single(items["t-3"]["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "accept_single_undone"
        ]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["detail"], "task t-3")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/undone-acceptances/print", page)
        self.assertIn(f"/batch/{self.main}/undone-acceptances.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable undone acceptances", sheet)
        self.assertIn("Undone acceptances 2", sheet)
        self.assertIn("task t-3", sheet)
        self.assertIn("task t-1", sheet)
        self.assertIn("=Lead &lt;3833&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertLess(sheet.index("task t-3"), sheet.index("task t-1"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/undone-acceptances.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "undone_by", "when", "median_undone_acceptances_per_actor"],
        )
        self.assertEqual([r[3] for r in rows[1:]], ["1.00", "1.00"])
        self.assertEqual(len(rows), 1 + 2)
        self.assertEqual(rows[1][0], "task t-3")
        self.assertEqual(rows[1][1], "not recorded")
        self.assertEqual(rows[2][0], "task t-1")
        self.assertEqual(rows[2][1], "'=Lead <3833>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Undone acceptances 0", sheet)
        self.assertIn("No acceptance has been undone", sheet)
        status, raw = day.get(f"/batch/{self.companion}/undone-acceptances.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [["detail", "undone_by", "when", "median_undone_acceptances_per_actor"]],
        )
        for path in (
            "/batch/999999/undone-acceptances/print",
            "/batch/999999/undone-acceptances.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
