"""Printable deleted batches register and CSV (home screen).

Hand-calculated first: batches "=Gone <3781>", "Second gone3781"
and companion "Kept3781". Before any deletion the register is 0
named empty and the CSV is header only. Deleting "=Gone <3781>"
then "Second gone3781" (typed name each, reversing their imports)
records two batch_deleted events; the register shows Deleted
batches 2, newest first (Second gone3781 before =Gone <3781>),
each detail "batch '<name>' import reversed", actor not recorded,
and Kept3781 absent. Markup escaped on the sheet; CSV header + 2
rows newest first. Both read the same recorded events.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class DeletedBatchesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.first = make_batch(self.store, "=Gone <3781>")
        self.second = make_batch(self.store, "Second gone3781")
        self.kept = make_batch(self.store, "Kept3781")

    def tearDown(self) -> None:
        self.day.close()

    def test_deleted_batches_register_same_record(self) -> None:
        day = self.day
        status, page = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("/batches/deleted/print", page)
        self.assertIn("/batches/deleted.csv", page)

        # Empty register first: 0 named, CSV header only.
        status, sheet = day.get("/batches/deleted/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable deleted batches", sheet)
        self.assertIn("Deleted batches 0", sheet)
        self.assertIn("No batch has been deleted yet", sheet)
        status, raw = day.get("/batches/deleted.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)

        self.store.delete_batch(self.first, "=Gone <3781>")
        self.store.delete_batch(self.second, "Second gone3781")

        status, sheet = day.get("/batches/deleted/print")
        self.assertEqual(status, 200)
        self.assertIn("Deleted batches 2", sheet)
        self.assertIn("Second gone3781", sheet)
        self.assertIn("=Gone &lt;3781&gt;", sheet)
        self.assertIn("import reversed", sheet)
        self.assertIn("not recorded", sheet)
        self.assertNotIn("Kept3781", sheet)
        # Newest first.
        self.assertLess(
            sheet.index("Second gone3781"), sheet.index("=Gone &lt;3781&gt;")
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)

        status, raw = day.get("/batches/deleted.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 2)
        self.assertIn("Second gone3781", rows[1][1])
        self.assertIn("=Gone <3781>", rows[2][1])
        self.assertNotIn("Kept3781", raw)


if __name__ == "__main__":
    unittest.main()
