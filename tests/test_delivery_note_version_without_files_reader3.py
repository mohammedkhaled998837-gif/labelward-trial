"""Delivery note CSV keeps a version that has no files.

Hand expectation: one withdrawn version (no 1, by Mona,
2026-12-01) and no delivery files. The screen report counts
versions 1, files 0. The CSV copy must carry that one version
as one row with the file fields blank, never header only, so
the paper copy cannot disagree with the screen.
"""

import csv
import io
import unittest

from labelward.delivery_print import delivery_print_csv, delivery_print_report


class DeliveryNoteVersionWithoutFilesTest(unittest.TestCase):
    def test_version_without_files_stays_in_csv(self) -> None:
        versions = [
            {
                "version_no": 1,
                "kind": "delivery",
                "status": "withdrawn",
                "reason": "client cancelled",
                "created_by": "Mona",
                "created_at": "2026-12-01",
                "recorded_date": "2026-12-01",
            }
        ]
        report = delivery_print_report(versions, [])
        self.assertEqual(report["versions"], 1)
        self.assertEqual(report["files"], 0)
        rows = list(csv.DictReader(io.StringIO(delivery_print_csv(report))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["version_no"], "1")
        self.assertEqual(rows[0]["status"], "withdrawn")
        self.assertEqual(rows[0]["version_created_by"], "Mona")
        self.assertEqual(rows[0]["file_id"], "")
        self.assertEqual(rows[0]["filename"], "")
        self.assertEqual(rows[0]["median_delivered_tasks_per_file"], "undefined")


if __name__ == "__main__":
    unittest.main()
