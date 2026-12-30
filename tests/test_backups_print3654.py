"""Printable backups list for the folder the lead enters.

Hand-calculated first: the folder holds =evil.sqlite3 (5 bytes,
manifest sha "abc3654"), <b>.sqlite3 (3 bytes, no manifest) and
plain.sqlite3 (2 bytes, manifest unreadable), plus notes.txt which
is not a backup. So backups 3, with manifest 1, without manifest 2,
total bytes 5+3+2 = 10. The sheet and CSV read the same
list_backups rows as the Backup screen; no folder is assumed, so
print/CSV without a folder refuse by name.
"""

import json
import os
import tempfile
import unittest
import urllib.parse

from tests.http_helper import HttpDay


class BackupsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.folder = self.tmp.name

    def tearDown(self) -> None:
        self.day.close()
        self.tmp.cleanup()

    def write(self, name: str, data: bytes) -> None:
        with open(os.path.join(self.folder, name), "wb") as handle:
            handle.write(data)

    def test_printable_list_same_rows_as_screen_and_csv(self) -> None:
        self.write("=evil.sqlite3", b"12345")
        self.write(
            "=evil.manifest.json",
            json.dumps({"sha256": "abc3654"}).encode(),
        )
        self.write("<b>.sqlite3", b"123")
        self.write("plain.sqlite3", b"12")
        self.write("plain.manifest.json", b"not json")
        self.write("notes.txt", b"ignore me")
        query = urllib.parse.urlencode({"folder": self.folder})

        status, page = self.day.get(f"/backup?{query}")
        self.assertEqual(status, 200)
        self.assertIn(f"/backup/print?{query}", page)
        self.assertIn(f"/backup.csv?{query}", page)

        status, sheet = self.day.get(f"/backup/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Printable backups", sheet)
        for text in (
            "Backups 3",
            "With manifest 1",
            "Without manifest 2",
            "Total bytes 10",
            "abc3654",
            "no manifest",
            "&lt;b&gt;.sqlite3",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("notes.txt", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = self.day.get(f"/backup.csv?{query}")
        self.assertEqual(status, 200)
        lines = raw.strip().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertIn("'=evil.sqlite3", raw)
        self.assertIn("abc3654", raw)
        self.assertNotIn("notes.txt", raw)

    def test_no_folder_assumed_and_empty_named(self) -> None:
        for path in ("/backup/print", "/backup.csv"):
            status, body = self.day.get(path)
            self.assertEqual(status, 400)
            self.assertIn("no backup folder is assumed", body)
        query = urllib.parse.urlencode({"folder": self.folder})
        status, sheet = self.day.get(f"/backup/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Backups 0", sheet)
        self.assertIn("No backups in this folder yet.", sheet)
        status, raw = self.day.get(f"/backup.csv?{query}")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
