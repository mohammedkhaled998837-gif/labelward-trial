"""Printable batches list sheet.

Hand-calculated first: three batches. =Alpha classification,
3 tasks, active. <Beta> classification, 2 tasks, active. Gamma
classification, 1 task excluded, then archived by QA lead
"client done". Totals: batches 3, active 2, archived 1, tasks 6
(active tasks 5, archived tasks 1). The archived batch is named
with who/why outside the active count; the CSV carries the same
three rows with the formula name escaped as '=Alpha.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        for name, count in (("=Alpha", 3), ("<Beta>", 2), ("Gamma", 1)):
            lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(count)]
            result = parse_csv("\n".join(lines) + "\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            if name == "Gamma":
                item = store.list_items(batch_id)[0]
                store.exclude_item(item["id"], "duplicate", "QA lead")
                store.archive_batch(batch_id, "QA lead", "client done")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_batches_as_screen_and_csv(self) -> None:
        day = self.day
        batches = self.day.store.list_batches()
        self.assertEqual(len(batches), 3)
        self.assertEqual(sum(b["item_count"] for b in batches), 6)
        status, page = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("/batches/print", page)
        self.assertIn("/batches.csv", page)
        self.assertIn("=Alpha", page)
        status, sheet = day.get("/batches/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batches", sheet)
        self.assertIn("Batches 3", sheet)
        self.assertIn("Active 2", sheet)
        self.assertIn("Archived 1", sheet)
        self.assertIn("Tasks 6", sheet)
        self.assertIn("Active tasks 5", sheet)
        self.assertIn("Archived tasks 1", sheet)
        self.assertIn("=Alpha", sheet)
        self.assertIn("&lt;Beta&gt;", sheet)
        self.assertNotIn("<Beta>", sheet)
        self.assertIn("positive, negative", sheet)
        self.assertIn("archived by QA lead: client done", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/batches.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        by_name = {row[1]: row for row in rows[1:]}
        self.assertEqual(by_name["'=Alpha"][2:5], ["classification", "3", "active"])
        self.assertEqual(by_name["<Beta>"][2:5], ["classification", "2", "active"])
        self.assertEqual(by_name["Gamma"][2:5], ["classification", "1", "archived"])
        self.assertIn("client done", by_name["Gamma"][6])

    def test_empty_named(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/batches/print")
            self.assertEqual(status, 200)
            self.assertIn("Batches 0", sheet)
            self.assertIn("No batches yet.", sheet)
            status, raw = empty.get("/batches.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.strip().splitlines()), 1)
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
