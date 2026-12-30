"""Median backup size beside the backup totals.

Hand-calculated first: backup sizes 100, 300, and 200 bytes sort
to 100/200/300, so the median is 200.00 bytes beside total 600
bytes. Adding a 1000-byte backup gives sorted 100/200/300/1000
and median (200 + 300) / 2 = 250.00 bytes. An empty folder has
an undefined median, never 0.
"""

import csv
import io
import os
import tempfile
import unittest
import urllib.parse

from tests.http_helper import HttpDay


class MedianBackupSizeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.folder = self.tmp.name

    def tearDown(self) -> None:
        self.day.close()
        self.tmp.cleanup()

    def write(self, name: str, size: int) -> None:
        with open(os.path.join(self.folder, name), "wb") as handle:
            handle.write(b"x" * size)

    def test_median_backup_size_screen_print_csv(self) -> None:
        self.write("a4892.sqlite3", 100)
        self.write("b4892.sqlite3", 300)
        self.write("c4892.sqlite3", 200)
        query = urllib.parse.urlencode({"folder": self.folder})

        status, page = self.day.get(f"/backup?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median backup size 200.00 bytes", page)

        status, sheet = self.day.get(f"/backup/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Total bytes 600", sheet)
        self.assertIn("Median backup size 200.00 bytes", sheet)

        status, raw = self.day.get(f"/backup.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertIn("median_backup_size_bytes", rows[0])
        column = rows[0].index("median_backup_size_bytes")
        self.assertEqual([row[column] for row in rows[1:]], ["200.00"] * 3)

        self.write("d4892.sqlite3", 1000)
        status, sheet = self.day.get(f"/backup/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Total bytes 1600", sheet)
        self.assertIn("Median backup size 250.00 bytes", sheet)
        status, raw = self.day.get(f"/backup.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        column = rows[0].index("median_backup_size_bytes")
        self.assertEqual([row[column] for row in rows[1:]], ["250.00"] * 4)

    def test_empty_folder_median_undefined(self) -> None:
        query = urllib.parse.urlencode({"folder": self.folder})
        status, page = self.day.get(f"/backup?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median backup size undefined", page)
        status, sheet = self.day.get(f"/backup/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Backups 0", sheet)
        self.assertIn("Median backup size undefined", sheet)
        status, raw = self.day.get(f"/backup.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertIn("median_backup_size_bytes", rows[0])


if __name__ == "__main__":
    unittest.main()
