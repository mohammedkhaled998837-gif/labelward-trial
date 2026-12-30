"""Printable projects sheet.

Hand-calculated first: three projects — =Alpha active holding the
one imported batch, <Beta> merged into =Alpha, Gamma withdrawn
with no batches. Projects 3, active 1, merged 1, withdrawn 1,
batches counted 1. The CSV carries the same three rows with the
formula name escaped as '=Alpha.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ProjectsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.alpha = self.store.create_project("=Alpha", "QA lead")
        self.beta = self.store.create_project("<Beta>", "QA lead")
        self.gamma = self.store.create_project("Gamma", "QA lead")
        result = parse_csv("id,text\nP1,first message\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "projects batch",
            "classification",
            LABELS,
            "csv",
            result,
            project_answer=f"existing:{self.alpha['id']}",
            project_actor="QA lead",
        )
        assert isinstance(batch_id, int)
        self.store.merge_projects(
            self.beta["id"], self.alpha["id"], "QA lead", "same client"
        )
        self.store.withdraw_project(self.gamma["id"], "QA lead", "client left")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_projects_as_screen_and_csv(self) -> None:
        day = self.day
        projects = self.store.list_projects()
        self.assertEqual(len(projects), 3)
        status, page = day.get("/projects")
        self.assertEqual(status, 200)
        self.assertIn("/projects/print", page)
        self.assertIn("/projects.csv", page)
        status, sheet = day.get("/projects/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable projects", sheet)
        self.assertIn("Projects 3", sheet)
        self.assertIn("Active 1", sheet)
        self.assertIn("Merged 1", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("Batches counted 1", sheet)
        self.assertIn("=Alpha", sheet)
        self.assertIn("&lt;Beta&gt;", sheet)
        self.assertNotIn("<Beta>", sheet)
        self.assertIn("merged into =Alpha", sheet)
        self.assertIn("withdrawn: client left", sheet)
        self.assertIn("Gamma", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/projects.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "project",
                "state",
                "batches",
                "detail",
                "median_batches_per_active_project",
                "median_history_entries_per_active_project",
                "median_active_projects_per_creator",
            ],
        )
        self.assertEqual(len(rows), 4)
        by_name = {row[0]: row for row in rows[1:]}
        self.assertEqual(
            by_name["'=Alpha"][1:], ["active", "1", "", "1.00", "1.00", "1.00"]
        )
        self.assertEqual(
            by_name["<Beta>"][1:],
            ["merged", "0", "merged into =Alpha", "1.00", "1.00", "1.00"],
        )
        self.assertEqual(
            by_name["Gamma"][1:],
            ["withdrawn", "0", "withdrawn: client left", "1.00", "1.00", "1.00"],
        )

    def test_empty_projects_sheet_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Projects 0", sheet)
            self.assertIn("No projects yet.", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
