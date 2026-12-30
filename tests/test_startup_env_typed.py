import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class StartupEnvTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.db_path = self.root / "labelward.sqlite3"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_startup(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        env = dict(
            os.environ,
            LABELWARD_DB=str(self.db_path),
            LABELWARD_HOST="127.0.0.1",
            LABELWARD_PORT="8763",
        )
        env.update(overrides)
        return subprocess.run(
            [sys.executable, "-m", "labelward"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def assert_refused(
        self, result: subprocess.CompletedProcess[str], variable: str
    ) -> None:
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn("Labelward cannot start", output)
        self.assertIn(variable, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn("Labelward on http", output)

    def test_poisoned_port_spellings_refused_by_name_nothing_created(self) -> None:
        for typed in (
            "87_63",
            "+8763",
            "8763.0",
            "",
            "0",
            "65536",
            "\x0b8763",
            "9" * 5000,
        ):
            with self.subTest(typed=typed):
                result = self.run_startup(LABELWARD_PORT=typed)
                self.assert_refused(result, "LABELWARD_PORT")
                self.assertFalse(self.db_path.exists())

    def test_blank_or_control_host_refused_by_name_nothing_created(self) -> None:
        for typed in ("", "   ", "127.0.0.1 ", "\x1blocalhost"):
            with self.subTest(typed=typed):
                result = self.run_startup(LABELWARD_HOST=typed)
                self.assert_refused(result, "LABELWARD_HOST")
                self.assertFalse(self.db_path.exists())

    def test_empty_or_control_db_refused_by_name(self) -> None:
        for typed in ("", f"{self.root}/\x0bdb.sqlite3"):
            with self.subTest(typed=typed):
                result = self.run_startup(LABELWARD_DB=typed)
                self.assert_refused(result, "LABELWARD_DB")

    def test_arabic_indic_padded_port_starts_and_answers_health(self) -> None:
        port = free_port()
        arabic = str(port).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        env = dict(
            os.environ,
            LABELWARD_DB=str(self.db_path),
            LABELWARD_HOST="127.0.0.1",
            LABELWARD_PORT=f" {arabic}\t",
        )
        proc = subprocess.Popen(
            [sys.executable, "-m", "labelward"],
            cwd=REPO_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            body = ""
            for _ in range(300):
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health", timeout=1
                    ) as response:
                        body = response.read().decode()
                    break
                except OSError:
                    time.sleep(0.1)
            self.assertEqual(body, "ok\n")
            self.assertTrue(self.db_path.exists())
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
