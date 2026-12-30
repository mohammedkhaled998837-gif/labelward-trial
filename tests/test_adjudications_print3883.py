"""Printable adjudications register sheet and CSV per batch.

Hand-calculated first: adjudicate t-1 positive by =Lead <3883>
(reason "clear praise") and t-2 negative by Omar3883 (reason
"clear complaint"), then re-adjudicate t-1 negative by Omar3883
(reason "second look"). Register: Adjudications 3, newest first
t-1 negative (changed from 'positive' by =Lead <3883> named)
before t-2 before t-1 positive; CSV header+3, formula-escaped.
Companion batch adjudicated nothing: 0 named empty, CSV header
only. Both read the same list_events rows as the batch screen's
event log, filtered to adjudicated.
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


class AdjudicationsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Adjudications main")
        self.companion = make_batch(self.store, "Adjudications companion")
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.adjudicate(
            items["t-1"]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "clear praise",
            "=Lead <3883>",
        )
        self.store.adjudicate(
            items["t-2"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "clear complaint",
            "Omar3883",
        )
        self.store.adjudicate(
            items["t-1"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "second look",
            "Omar3883",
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
            if e["kind"] == "adjudicated"
        ]
        self.assertEqual(len(events), 3)
        self.assertIn("second look", events[0]["detail"] or "")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/adjudications/print", page)
        self.assertIn(f"/batch/{self.main}/adjudications.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudications", sheet)
        self.assertIn("Adjudications 3", sheet)
        self.assertIn("second look", sheet)
        self.assertIn("changed from &#x27;positive&#x27;", sheet)
        self.assertIn("clear complaint", sheet)
        self.assertIn("clear praise", sheet)
        self.assertIn("=Lead &lt;3883&gt;", sheet)
        self.assertLess(sheet.index("second look"), sheet.index("clear complaint"))
        self.assertLess(sheet.index("clear complaint"), sheet.rindex("clear praise"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/adjudications.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "adjudicated_by", "when", "median_adjudications_per_actor"],
        )
        self.assertEqual([r[-1] for r in rows[1:]], ["1.50"] * 3)
        self.assertEqual(len(rows), 1 + 3)
        self.assertIn("second look", rows[1][0])
        self.assertEqual(rows[1][1], "Omar3883")
        self.assertEqual(rows[3][1], "'=Lead <3883>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Adjudications 0", sheet)
        self.assertIn("No task has been adjudicated", sheet)
        status, raw = day.get(f"/batch/{self.companion}/adjudications.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [["detail", "adjudicated_by", "when", "median_adjudications_per_actor"]],
        )
        for path in (
            "/batch/999999/adjudications/print",
            "/batch/999999/adjudications.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
