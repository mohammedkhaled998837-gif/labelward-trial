"""Printable month project split sheet and CSV.

Hand-calculated first: project "=Alpha <3770>" batch 3 tasks, no
project batch 2 tasks, nothing labeled. Alpha imported 3 =
delivered 0 + excluded 0 + unlabeled 3, classification finals 0,
agreed original 0/0 not measurable; Unassigned imported 2,
unlabeled 2; Total imported 5, unlabeled 5. Markup escaped on
the sheet, CSV formula cells escaped, period dates on every CSV
row. An empty period names the zero Unassigned and Total rows
with a header + 2 CSV, and no chosen period is refused by name.
Both read the same store.month project_split as the Month screen
Projects section; the printable month sheet and month CSV carry
totals, batch and labeler rows, not this split.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthProjectsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        alpha = self.store.create_project("=Alpha <3770>", "Lead3770")
        self.import_batch("Alpha batch", 3, f"existing:{alpha['id']}")
        self.import_batch("Plain batch", 2, "none")

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self, name: str, tasks: int, answer: str) -> None:
        text = "id,text\n" + "".join(
            f"{name}-{n},task {n}\n" for n in range(1, tasks + 1)
        )
        result = parse_csv(text, LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = self.store.create_batch_from_import(
            name,
            "classification",
            LABELS,
            "csv",
            result,
            project_answer=answer,
            project_actor="Lead3770",
        )
        self.assertIsNotNone(batch_id)

    def test_printable_month_projects_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Projects", page)
        self.assertIn("=Alpha &lt;3770&gt;", page)
        self.assertIn("/month/projects/print", page)
        self.assertIn("/month/projects.csv", page)

        status, sheet = day.get(f"/month/projects/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month projects", sheet)
        for text in (
            "Projects 2",
            "=Alpha &lt;3770&gt;",
            "Unassigned",
            "Total",
            "not measurable",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/month/projects.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        header = rows[0]
        by_project = {row[header.index("project")]: row for row in rows[1:]}
        alpha = by_project["'=Alpha <3770>"]
        self.assertEqual(alpha[header.index("start")], "2000-01-01")
        self.assertEqual(alpha[header.index("end")], "2100-01-01")
        self.assertEqual(alpha[header.index("imported")], "3")
        self.assertEqual(alpha[header.index("delivered")], "0")
        self.assertEqual(alpha[header.index("excluded")], "0")
        self.assertEqual(alpha[header.index("unlabeled")], "3")
        self.assertEqual(alpha[header.index("classification_finals")], "0")
        self.assertEqual(alpha[header.index("agreed_original")], "0")
        self.assertEqual(alpha[header.index("compared_original")], "0")
        unassigned = by_project["Unassigned"]
        self.assertEqual(unassigned[header.index("imported")], "2")
        self.assertEqual(unassigned[header.index("unlabeled")], "2")
        total = by_project["Total"]
        self.assertEqual(total[header.index("imported")], "5")
        self.assertEqual(total[header.index("unlabeled")], "5")

    def test_empty_named_and_no_period_refused(self) -> None:
        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/projects/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Projects 1", sheet)
        self.assertIn("Unassigned", sheet)
        self.assertIn("Total", sheet)
        status, raw = day.get(f"/month/projects.csv?{empty}")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 3)
        for path in ("/month/projects/print", "/month/projects.csv"):
            status, body = day.get(path)
            self.assertEqual(status, 400, path)
            self.assertIn("no period is assumed", body)


if __name__ == "__main__":
    unittest.main()
