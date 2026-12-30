"""Printable dashboard sheet and CSV.

Hand-calculated first: three batches imported from CSV.
=Alpha classification 3 tasks, <Beta> classification 2 tasks
(both excluded, then archived "client paused" by QA lead), Gamma
classification 1 task. Totals: batches 3, standing 2, archived 1,
tasks 6 (3+2+1). Three import reports, all shown: read 6
(3+2+1), imported 6, rejected 0. The CSV carries the same three
batch rows with the formula name escaped as '=Alpha and the
archived row named with its reason. An empty dashboard names no
batches and no imports, and its CSV is the header only.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DashboardPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        for name, count in (("=Alpha", 3), ("<Beta>", 2), ("Gamma", 1)):
            lines = ["id,text"] + [f"t-{i},message {i}" for i in range(count)]
            result = parse_csv("\n".join(lines) + "\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            if name == "<Beta>":
                for item in store.list_items(batch_id):
                    store.exclude_item(item["id"], "not usable", "QA lead")
                store.archive_batch(batch_id, "QA lead", "client paused")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_dashboard_as_screen_and_csv(self) -> None:
        day = self.day
        batches = self.day.store.list_batches()
        self.assertEqual(len(batches), 3)
        self.assertEqual(sum(b["item_count"] for b in batches), 6)
        status, page = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("/dashboard/print", page)
        self.assertIn("/dashboard.csv", page)
        self.assertIn("=Alpha", page)
        self.assertIn("Gamma", page)
        status, sheet = day.get("/dashboard/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable dashboard", sheet)
        self.assertIn("Batches 3", sheet)
        self.assertIn("Standing 2", sheet)
        self.assertIn("Archived 1", sheet)
        self.assertIn("Tasks 6", sheet)
        self.assertIn("Import reports 3", sheet)
        self.assertIn("Read 6", sheet)
        self.assertIn("Imported 6", sheet)
        self.assertIn("Rejected 0", sheet)
        self.assertIn("=Alpha", sheet)
        self.assertIn("&lt;Beta&gt;", sheet)
        self.assertNotIn("<Beta>", sheet)
        self.assertIn("archived: client paused", sheet)
        self.assertIn("positive, negative", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        status, raw = day.get("/dashboard.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            rows[0],
            ["batch", "type", "tasks", "labels", "project", "created", "state"],
        )
        by_name = {row[0]: row for row in rows[1:]}
        self.assertEqual(by_name["'=Alpha"][2], "3")
        self.assertEqual(by_name["<Beta>"][2], "2")
        self.assertIn("archived: client paused", by_name["<Beta>"][6])
        self.assertEqual(by_name["Gamma"][6], "standing")

    def test_empty_dashboard_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/dashboard/print")
            self.assertEqual(status, 200)
            self.assertIn("Batches 0", sheet)
            self.assertIn("No batches yet.", sheet)
            self.assertIn("No imports yet.", sheet)
            self.assertNotIn("<form", sheet)
            status, raw = day.get("/dashboard.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.strip().splitlines()), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
