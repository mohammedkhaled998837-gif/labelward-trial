"""Printable backup decisions register sheet and CSV.

Hand-calculated first: before any backup the register is
Decisions 0 named empty, CSV header only. Create a backup by
"=Lead <3921>", create a second by Mona3921, restore the first
to a separate copy by Omar3921. The register carries
Decisions 3 = created 2 + restored 1, newest first:
Omar3921's restore before Mona3921's creation before
=Lead <3921>'s creation. Both read the same backup-created /
backup-restored events the store writes; the backups sheet
lists files in an entered folder only.
"""

import csv
import io
import tempfile
import unittest
from pathlib import Path
from typing import cast

from tests.http_helper import HttpDay


class BackupDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.day.close()
        self.tmp.cleanup()

    def decide(self) -> str:
        first = self.store.create_backup(
            str(self.root / "backups"), created_by="=Lead <3921>"
        )
        self.store.create_backup(str(self.root / "backups"), created_by="Mona3921")
        self.store.restore_backup(
            first["backup_path"],
            str(self.root / "restored.sqlite3"),
            actor="Omar3921",
        )
        return cast(str, first["backup_file"])

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable backup decisions", empty)
        self.assertIn("Decisions 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        backup_file = self.decide()
        status, screen = self.day.get("/backup")
        self.assertEqual(status, 200)
        self.assertIn("/backup/decisions/print", screen)
        self.assertIn("/backup/decisions.csv", screen)

        status, sheet = self.day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("created 2", sheet)
        self.assertIn("restored 1", sheet)
        self.assertIn(backup_file, sheet)
        self.assertLess(sheet.index("Omar3921"), sheet.index("Mona3921"))
        self.assertLess(sheet.index("Mona3921"), sheet.index("=Lead &lt;3921&gt;"))
        self.assertNotIn("=Lead <3921>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            ["decision", "detail", "by", "when", "median_backup_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual([r[0] for r in rows[1:]], ["restored", "created", "created"])
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Omar3921", "Mona3921", "'=Lead <3921>"],
        )
        self.assertIn("restored to", rows[1][1])
        self.assertIn("sha256", rows[3][1])


if __name__ == "__main__":
    unittest.main()
