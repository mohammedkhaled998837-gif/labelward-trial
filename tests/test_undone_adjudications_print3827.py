"""Printable undone adjudications register sheet and CSV per batch.

Hand-calculated first: adjudicate t-1 positive by =Lead <3827>
(reason "clear praise") and t-2 negative by Omar3827 (reason
"clear complaint"), then undo t-1 by =Lead <3827> and undo t-2
with no actor. Register: Undone adjudications 2, newest first
t-2 ("task t-2: was 'negative' by Omar3827 — clear complaint",
actor not recorded) before t-1 (actor =Lead <3827>, CSV formula-
escaped). Companion batch undid nothing: 0 named empty, CSV
header only. Both read the same list_events rows as the batch
screen's event log, filtered to adjudication_undone.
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


class UndoneAdjudicationsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Undone main")
        self.companion = make_batch(self.store, "Undone companion")
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.adjudicate(
            items["t-1"]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "clear praise",
            "=Lead <3827>",
        )
        self.store.adjudicate(
            items["t-2"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "clear complaint",
            "Omar3827",
        )
        self.assertTrue(
            self.store.undo_adjudication(items["t-1"]["id"], "=Lead <3827>")
        )
        self.assertTrue(self.store.undo_adjudication(items["t-2"]["id"]))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "adjudication_undone"
        ]
        self.assertEqual(len(events), 2)
        self.assertIn("task t-2", events[0]["detail"] or "")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/undone-adjudications/print", page)
        self.assertIn(f"/batch/{self.main}/undone-adjudications.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/undone-adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable undone adjudications", sheet)
        self.assertIn("Undone adjudications 2", sheet)
        self.assertIn("task t-2: was &#x27;negative&#x27; by Omar3827", sheet)
        self.assertIn("clear complaint", sheet)
        self.assertIn("clear praise", sheet)
        self.assertIn("not recorded", sheet)
        self.assertIn("=Lead &lt;3827&gt;", sheet)
        self.assertLess(sheet.index("task t-2"), sheet.index("task t-1"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/undone-adjudications.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "undone_by", "when", "median_undone_adjudications_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertIn("task t-2", rows[1][0])
        self.assertEqual(rows[1][1], "not recorded")
        self.assertEqual(rows[2][1], "'=Lead <3827>")
        self.assertEqual([row[3] for row in rows[1:]], ["1.00", "1.00"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/undone-adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Undone adjudications 0", sheet)
        self.assertIn("No adjudication has been undone", sheet)
        status, raw = day.get(f"/batch/{self.companion}/undone-adjudications.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [["detail", "undone_by", "when", "median_undone_adjudications_per_actor"]],
        )
        for path in (
            "/batch/999999/undone-adjudications/print",
            "/batch/999999/undone-adjudications.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
