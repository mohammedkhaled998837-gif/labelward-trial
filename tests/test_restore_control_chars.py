import pathlib
import tempfile
import unittest

from labelward.store import Store, StoreError

# Worked example: one clean backup exists. Every poisoned verify or
# restore below is refused naming the field and code, creates no
# target file, and records no backup-restored event (count stays 0).
# The clean restore with an Arabic actor containing a tab succeeds,
# the target exists, and exactly one event stores the actor whole.


class RestoreControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.store = Store(str(self.root / "live.sqlite3"))
        manifest = self.store.create_backup(str(self.root / "backups"), "ليلى")
        self.backup = str(manifest["backup_path"])
        self.manifest = str(manifest["manifest_path"])

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def restored_events(self) -> list[str | None]:
        rows = self.store.db.execute(
            "SELECT actor FROM events WHERE kind = 'backup-restored'"
        ).fetchall()
        return [row[0] for row in rows]

    def test_poisoned_verify_paths_refused(self) -> None:
        for path, field, code in [
            (self.backup + "\x85", "backup path", "U+0085"),
            ("\x0b" + self.backup, "backup path", "U+000B"),
            (self.backup + "\x01", "backup path", "U+0001"),
        ]:
            with self.assertRaises(StoreError) as caught:
                self.store.verify_backup(path)
            self.assertIn(field, str(caught.exception))
            self.assertIn(code, str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            self.store.verify_backup(self.backup, self.manifest + "\x0c")
        self.assertIn("manifest path", str(caught.exception))
        self.assertIn("U+000C", str(caught.exception))
        self.assertTrue(self.store.verify_backup(self.backup)["ok"])

    def test_poisoned_restore_refused_nothing_written(self) -> None:
        target = self.root / "restored.sqlite3"
        cases = [
            ({"backup_path": self.backup + "\x85"}, "backup path", "U+0085"),
            ({"target_path": str(target) + "\x0b"}, "restore target path", "U+000B"),
            ({"manifest_path": "\x7f" + self.manifest}, "manifest path", "U+007F"),
            ({"actor": "ليلى\x0c"}, "who restores this backup", "U+000C"),
            ({"actor": "\x85ليلى"}, "who restores this backup", "U+0085"),
            ({"actor": "lead\n"}, "who restores this backup", "U+000A"),
        ]
        for extra, field, code in cases:
            kwargs: dict[str, str] = {"target_path": str(target), "actor": "ليلى"}
            kwargs.update(extra)
            backup_path = kwargs.pop("backup_path", self.backup)
            with self.assertRaises(StoreError) as caught:
                self.store.restore_backup(backup_path, **kwargs)
            self.assertIn(field, str(caught.exception))
            self.assertIn(code, str(caught.exception))
            self.assertFalse(target.exists())
            self.assertEqual(self.restored_events(), [])

    def test_clean_arabic_actor_with_tab_restores_whole(self) -> None:
        target = self.root / "نسخة.sqlite3"
        result = self.store.restore_backup(self.backup, str(target), actor="ليلى\tحسن")
        self.assertTrue(target.exists())
        self.assertEqual(result["target_path"], str(target))
        self.assertEqual(self.restored_events(), ["ليلى\tحسن"])


if __name__ == "__main__":
    unittest.main()
