"""Printable batch project sheet and CSV for one batch.

Hand-calculated first: main batch starts Unassigned, is assigned to
new project "=Alpha <3764>" by "=Lead <3764>", then to No project
by Lead, then to new project Beta3764 by Lead. Current project is
Beta3764; changes 3, newest first (Unassigned -> Beta3764,
=Alpha <3764> -> Unassigned, Unassigned -> =Alpha <3764>), each
with its written reason. Markup escaped on the sheet, CSV formula
cells escaped. The companion batch is untouched: current Unassigned
(No project), changes 0 named empty, CSV carries its current row
only. Both read the same batch project and project-history rows
as the batch screen.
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


class BatchProjectPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Project main")
        self.companion = make_batch(self.store, "Project companion")
        self.store.assign_batch_project(
            self.main, "new:=Alpha <3764>", "=Lead <3764>", "first home"
        )
        self.store.assign_batch_project(self.main, "none", "Lead", "client paused")
        self.store.assign_batch_project(
            self.main, "new:Beta3764", "Lead", "new contract"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_batch_project_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Project: Beta3764", page)
        self.assertIn(f"/batch/{self.main}/project/print", page)
        self.assertIn(f"/batch/{self.main}/project.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch project", sheet)
        for text in (
            "Project main",
            "Current project: Beta3764",
            "Changes 3",
            "=Alpha &lt;3764&gt;",
            "=Lead &lt;3764&gt;",
            "Unassigned",
            "first home",
            "client paused",
            "new contract",
        ):
            self.assertIn(text, sheet)
        # Changes newest first by their written reasons.
        self.assertLess(sheet.index("new contract"), sheet.index("client paused"))
        self.assertLess(sheet.index("client paused"), sheet.index("first home"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)

        status, raw = day.get(f"/batch/{self.main}/project.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 1 + 3)
        self.assertEqual(rows[1][0], "current")
        self.assertEqual(rows[1][3], "Beta3764")
        self.assertEqual(
            [r[5] for r in rows[2:]],
            ["new contract", "client paused", "first home"],
        )
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Alpha <3764>", flat)
        self.assertIn("'=Lead <3764>", flat)

    def test_untouched_batch_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Current project: Unassigned (No project)", sheet)
        self.assertIn("Changes 0", sheet)
        self.assertIn("No project changes for this batch yet", sheet)
        status, raw = day.get(f"/batch/{self.companion}/project.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 1)
        self.assertEqual(rows[1][3], "Unassigned")
        for path in ("/batch/999999/project/print", "/batch/999999/project.csv"):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
