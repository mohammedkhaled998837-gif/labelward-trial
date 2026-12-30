"""Archive-year and restore-drill typed values refuse control chars.

Hand calc: an issued fiscal year (12 monthly batches of 1 agreed
task, delivered) archives once clean. Every poisoned typed value
below is refused naming its field and U+XXXX code, with zero
archive records and no bundle folder created; a poisoned drill
target/actor writes no drill copy and records no drill. Clean
Arabic folder/actor with tab and a two-line CRLF note archive
whole, and a clean Arabic drill actor drills ok.
"""

from __future__ import annotations

import os
import tempfile
import unittest

from labelward.store import Store
from labelward.store_common import StoreError
from tests.test_project_archive import issue_year


class ArchiveControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        issue_year(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_poisoned_archive_values_refused_nothing_written(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            cases = [
                ("2027-04\x0b", folder, "Lead", None, "fiscal year", "U+000B"),
                ("2027-04", folder + "\x0c", "Lead", None, "archive folder", "U+000C"),
                ("2027-04", folder + "\x01x", "Lead", None, "archive folder", "U+0001"),
                ("2027-04", folder, "Lead\x85", None, "who archives", "U+0085"),
                ("2027-04", folder, "Lead\n", None, "who archives", "U+000A"),
                ("2027-04", folder, "Lead", "note\x1b", "archive note", "U+001B"),
            ]
            for period, dest, actor, note, field, code in cases:
                with self.subTest(field=field, code=code):
                    with self.assertRaises(StoreError) as ctx:
                        self.store.archive_year(
                            period,
                            dest,
                            retention_until="2030-04-01",
                            actor=actor,
                            note=note,
                        )
                    self.assertIn(field, str(ctx.exception))
                    self.assertIn(code, str(ctx.exception))
            self.assertEqual(self.store.list_archives(), [])
            self.assertEqual(os.listdir(folder), [])

    def test_clean_arabic_archive_and_drill_whole(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            dest = os.path.join(folder, "أرشيف السنة")
            archive = self.store.archive_year(
                "2027-04",
                dest,
                retention_until="2030-04-01",
                actor="قائدة\tالجودة",
                note="سطر أول\r\nسطر ثانٍ\tبتبويب",
            )
            self.assertEqual(archive["created_by"], "قائدة\tالجودة")
            self.assertEqual(archive["note"], "سطر أول\r\nسطر ثانٍ\tبتبويب")
            self.assertTrue(os.path.isdir(archive["path"]))

            target = os.path.join(folder, "drill.sqlite3")
            for bad_target, bad_actor, field, code in [
                (target + "\x0b", "Lead", "drill target", "U+000B"),
                (target, "Lead\x7f", "who runs the restore drill", "U+007F"),
                (target, "Lead\r", "who runs the restore drill", "U+000D"),
            ]:
                with self.subTest(field=field, code=code):
                    with self.assertRaises(StoreError) as ctx:
                        self.store.drill_archive(
                            archive["id"], bad_target, actor=bad_actor
                        )
                    self.assertIn(field, str(ctx.exception))
                    self.assertIn(code, str(ctx.exception))
            self.assertFalse(os.path.exists(target))
            self.assertIsNone(self.store.list_archives()[0]["drill_result"])

            drill = self.store.drill_archive(
                archive["id"], target, actor="قائدة\tالجودة"
            )
            self.assertTrue(drill["ok"], drill)
            self.assertEqual(self.store.list_archives()[0]["drill_result"], "ok")


if __name__ == "__main__":
    unittest.main()
