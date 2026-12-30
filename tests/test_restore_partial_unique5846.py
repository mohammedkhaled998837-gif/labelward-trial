"""Restore must write its partial copy to a unique temp name.

A leftover ``<target>.restore-partial`` from an earlier interrupted
restore (or a second restore running at the same time) must never be
overwritten: the partial copy gets a fresh unique name beside the
target, and the leftover file stays byte for byte as it was.
"""

import pathlib
import tempfile
import unittest

from labelward.store import Store


class RestorePartialUniqueTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.store = Store(str(self.root / "live.sqlite3"))
        manifest = self.store.create_backup(str(self.root / "backups"))
        self.backup = manifest["backup_path"]

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_leftover_restore_partial_is_not_overwritten(self) -> None:
        target = self.root / "restored.sqlite3"
        leftover = pathlib.Path(str(target) + ".restore-partial")
        sentinel = b"partial copy from an interrupted restore\n"
        leftover.write_bytes(sentinel)

        result = self.store.restore_backup(self.backup, str(target))

        self.assertEqual(result["target_path"], str(target))
        restored = Store(str(target))
        try:
            self.assertEqual(restored.list_batches(), [])
        finally:
            restored.close()
        # The leftover keeps its exact bytes and no new partial
        # file is left beside the target after a clean restore.
        self.assertEqual(leftover.read_bytes(), sentinel)
        partials = sorted(
            path.name for path in self.root.iterdir() if ".restore-partial" in path.name
        )
        self.assertEqual(partials, [leftover.name])

    def test_two_restores_to_same_target_name_leave_no_partial(self) -> None:
        target = self.root / "restored.sqlite3"
        self.store.restore_backup(self.backup, str(target))
        self.store.restore_backup(self.backup, str(target), confirm_overwrite=True)
        partials = [
            path.name for path in self.root.iterdir() if ".restore-partial" in path.name
        ]
        self.assertEqual(partials, [])


if __name__ == "__main__":
    unittest.main()
