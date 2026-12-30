import pathlib
import tempfile
import unittest

from labelward.store import Store, StoreError


class BackupControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.store = Store(str(self.root / "live.sqlite3"))

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_poisoned_folder_and_creator_refused_nothing_written(self) -> None:
        # Hand calc: every poisoned spelling is refused by name and the
        # clean folder is never created, so zero backup files exist.
        for typed, code in (
            ("backups\x0b", "U+000B"),
            ("\x0cbackups", "U+000C"),
            ("backups\x85", "U+0085"),
            ("back\x01ups", "U+0001"),
        ):
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as caught:
                    self.store.create_backup(str(self.root / typed), "سارة")
                self.assertIn("backup folder", str(caught.exception))
                self.assertIn(code, str(caught.exception))
        self.assertFalse((self.root / "backups").exists())

        target = self.root / "clean"
        for typed, code in (
            ("\x0bسارة", "U+000B"),
            ("سارة\x85", "U+0085"),
            ("سا\x01رة", "U+0001"),
            ("سارة\n", "U+000A"),
        ):
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as caught:
                    self.store.create_backup(str(target), typed)
                self.assertIn("who creates the backup", str(caught.exception))
                self.assertIn(code, str(caught.exception))
        self.assertFalse(target.exists())

        with self.assertRaises(StoreError) as caught:
            self.store.list_backups(str(self.root / "backups\x0b"))
        self.assertIn("backup folder", str(caught.exception))
        self.assertIn("U+000B", str(caught.exception))

    def test_clean_arabic_folder_and_creator_stored_whole(self) -> None:
        folder = self.root / "نسخ احتياطية"
        manifest = self.store.create_backup(str(folder), "سارة\tالجودة")
        self.assertEqual(manifest["created_by"], "سارة\tالجودة")
        self.assertTrue(pathlib.Path(str(manifest["backup_path"])).exists())
        entries = self.store.list_backups(str(folder))
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["backup_file"], manifest["backup_file"])


if __name__ == "__main__":
    unittest.main()
