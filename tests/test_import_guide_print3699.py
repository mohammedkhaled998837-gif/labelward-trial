"""Printable import guide sheet.

Hand-calculated first: three projects. =Alpha3699 active, <Beta>
active, Gamma withdrawn with reason "pilot over": the Import screen
offers only the two active ones (plus No project / New project), so
offered 2, withdrawn 1, merged 0. The form's own choices: formats 3
(label_studio, coco, csv), task types 2 (classification, detection),
encodings 2 (utf-8, windows-1256), CSV columns id, text, image,
label, annotator, date; delimiters auto, comma, semicolon, tab;
date orders unambiguous, day_first, month_first; box coordinates
pixels, percent. Markup escaped; the CSV formula project name is
escaped as '=Alpha3699. With no projects at all the sheet names the
empty state and offered is 0, never a guessed project.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class ImportGuidePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        store.create_project("=Alpha3699", "Lead")
        store.create_project("<Beta>", "Lead")
        gamma = store.create_project("Gamma", "Lead")
        store.withdraw_project(gamma["id"], "Lead", "pilot over")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_guide_same_choices_as_screen_and_csv(self) -> None:
        day = self.day
        status, page = day.get("/import")
        self.assertEqual(status, 200)
        self.assertIn("/import/print", page)
        self.assertIn("/import.csv", page)
        self.assertIn("=Alpha3699", page)
        self.assertNotIn("Gamma", page)
        status, sheet = day.get("/import/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable import guide", sheet)
        self.assertIn("Projects offered 2", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("Formats 3", sheet)
        self.assertIn("Task types 2", sheet)
        self.assertIn("Encodings 2", sheet)
        self.assertIn("=Alpha3699", sheet)
        self.assertIn("&lt;Beta&gt;", sheet)
        self.assertNotIn("<Beta>", sheet)
        self.assertIn("Gamma", sheet)
        self.assertIn("pilot over", sheet)
        for choice in (
            "label_studio",
            "coco",
            "csv",
            "classification",
            "detection",
            "utf-8",
            "windows-1256",
            "annotator",
            "semicolon",
            "day_first",
            "pixels",
            "percent",
        ):
            self.assertIn(choice, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/import.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], ["section", "choice", "detail"])
        self.assertIn(["project", "'=Alpha3699", "offered"], rows)
        self.assertIn(["project", "<Beta>", "offered"], rows)
        self.assertIn(["project", "Gamma", "withdrawn: pilot over"], rows)
        self.assertIn(["format", "label_studio", "Label Studio JSON export"], rows)
        self.assertIn(
            [
                "encoding",
                "windows-1256",
                "Excel on Windows, plain 'CSV' with Arabic text",
            ],
            rows,
        )

    def test_empty_projects_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/import/print")
            self.assertEqual(status, 200)
            self.assertIn("Projects offered 0", sheet)
            self.assertIn("No projects yet", sheet)
            status, raw = day.get("/import.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertNotIn("project", [row[0] for row in rows[1:]])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
