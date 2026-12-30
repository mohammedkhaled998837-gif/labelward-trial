"""A backup folder holding a broken link or a folder named like a
backup must not crash the backup list.

Hand expectation: one real backup file of 3 bytes lists alone with
size 3; a broken symlink named *.sqlite3 and a directory named
*.sqlite3 are not backup files and are not listed.
"""

import os
import tempfile
import unittest

from labelward.store import Store


class BackupListBrokenEntryTest(unittest.TestCase):
    def test_broken_link_and_directory_are_not_listed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = Store(os.path.join(folder, "live.sqlite3"))
            backups = os.path.join(folder, "backups")
            os.mkdir(backups)
            with open(os.path.join(backups, "real.sqlite3"), "wb") as handle:
                handle.write(b"abc")
            os.symlink(
                os.path.join(backups, "gone.sqlite3"),
                os.path.join(backups, "labelward-backup-x.sqlite3"),
            )
            os.mkdir(os.path.join(backups, "labelward-backup-dir.sqlite3"))
            entries = store.list_backups(backups)
            self.assertEqual(
                [(e["backup_file"], e["size_bytes"]) for e in entries],
                [("real.sqlite3", 3)],
            )


if __name__ == "__main__":
    unittest.main()
