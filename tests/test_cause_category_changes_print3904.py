"""Printable cause-category changes register sheet and CSV.

Hand-calculated first: name categories "boundary missed" and
"tone missed". Rename boundary missed -> "boundary unclear" by
"=Lead <3904>", remove "tone missed" by Mona3904, rename
"boundary unclear" -> "edge unclear" by Omar3904. The register
carries changes 3 = renamed 2 + removed 1, newest first:
Omar3904's rename before Mona3904's removal before
=Lead <3904>'s rename, and the removed name stays listed.
Before any change the register is 0 named empty, CSV header
only. Both read the same cause-category-renamed /
cause-category-removed events the store writes; the standing
cause-category register shows current names only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class CauseCategoryChangesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.boundary = self.store.add_cause_category("boundary missed", "Lead3904")
        self.tone = self.store.add_cause_category("tone missed", "Lead3904")

    def tearDown(self) -> None:
        self.day.close()

    def change(self) -> None:
        self.store.rename_cause_category(
            self.boundary["id"], "boundary unclear", "=Lead <3904>"
        )
        self.store.remove_cause_category(self.tone["id"], "Mona3904")
        self.store.rename_cause_category(
            self.boundary["id"], "edge unclear", "Omar3904"
        )

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cause-category changes", empty)
        self.assertIn("Changes 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        self.change()
        status, screen = self.day.get("/errors")
        self.assertEqual(status, 200)
        self.assertIn("/errors/category-changes/print", screen)
        self.assertIn("/errors/category-changes.csv", screen)

        status, sheet = self.day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 3", sheet)
        self.assertIn("renamed 2", sheet)
        self.assertIn("removed 1", sheet)
        self.assertIn("tone missed", sheet)
        self.assertIn("boundary missed -&gt; boundary unclear", sheet)
        self.assertLess(sheet.index("Omar3904"), sheet.index("Mona3904"))
        self.assertLess(sheet.index("Mona3904"), sheet.index("=Lead &lt;3904&gt;"))
        self.assertNotIn("=Lead <3904>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            [
                "change",
                "detail",
                "by",
                "when",
                "median_cause_category_changes_per_actor",
            ],
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual([r[0] for r in rows[1:]], ["renamed", "removed", "renamed"])
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Omar3904", "Mona3904", "'=Lead <3904>"],
        )
        self.assertEqual(rows[1][1], "boundary unclear -> edge unclear")
        self.assertEqual(rows[2][1], "tone missed")
        self.assertEqual(rows[3][1], "boundary missed -> boundary unclear")


if __name__ == "__main__":
    unittest.main()
