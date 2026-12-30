import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from labelward.store import Store, StoreError

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CORRUPT_BYTES = b"this is not a sqlite database\n" * 8


def open_fds_for(path: pathlib.Path) -> list[str]:
    fd_dir = pathlib.Path("/proc/self/fd")
    if not fd_dir.exists():
        return []
    found = []
    for fd in fd_dir.iterdir():
        try:
            if os.readlink(fd) == str(path):
                found.append(fd.name)
        except OSError:
            continue
    return found


class CorruptDatabaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.db_path = self.root / "labelward.sqlite3"
        self.db_path.write_bytes(CORRUPT_BYTES)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_store_refuses_corrupt_file_by_name_and_closes_it(self) -> None:
        with self.assertRaises(StoreError) as caught:
            Store(str(self.db_path))

        message = str(caught.exception).lower()
        self.assertIn("corrupt", message)
        self.assertIn("not a labelward database", message)
        self.assertIn("set the file aside", message)
        self.assertIn("restore a backup", message)
        self.assertEqual(self.db_path.read_bytes(), CORRUPT_BYTES)
        self.assertEqual(open_fds_for(self.db_path), [])

        aside = self.root / "labelward-corrupt.sqlite3"
        self.db_path.rename(aside)
        aside.rename(self.db_path)
        self.assertEqual(self.db_path.read_bytes(), CORRUPT_BYTES)

    def test_startup_refuses_corrupt_file_by_name_with_exit_1(self) -> None:
        env = dict(
            os.environ,
            LABELWARD_DB=str(self.db_path),
            LABELWARD_HOST="127.0.0.1",
            LABELWARD_PORT="8763",
        )
        result = subprocess.run(
            [sys.executable, "-m", "labelward"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn("Labelward cannot start", output)
        self.assertIn("corrupt", output.lower())
        self.assertIn("restore a backup", output.lower())
        self.assertNotIn("Traceback", output)
        self.assertNotIn("Labelward on http", output)
        self.assertEqual(self.db_path.read_bytes(), CORRUPT_BYTES)
        self.assertEqual(open_fds_for(self.db_path), [])

    def test_startup_refuses_newer_schema_by_name_with_exit_1(self) -> None:
        newer = self.root / "newer.sqlite3"
        conn = sqlite3.connect(newer)
        conn.execute(f"PRAGMA user_version = {Store.SCHEMA_VERSION + 1}")
        conn.commit()
        conn.close()

        env = dict(
            os.environ,
            LABELWARD_DB=str(newer),
            LABELWARD_HOST="127.0.0.1",
            LABELWARD_PORT="8763",
        )
        result = subprocess.run(
            [sys.executable, "-m", "labelward"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn("Labelward cannot start", output)
        self.assertIn("newer", output.lower())
        self.assertIn("restore a backup", output.lower())
        self.assertNotIn("Traceback", output)
        self.assertNotIn("Labelward on http", output)


if __name__ == "__main__":
    unittest.main()
