"""--help prints usage; it must not open a database or start."""

import contextlib
import io
import os
import tempfile
import unittest

from labelward.__main__ import main


class HelpArg4579Test(unittest.TestCase):
    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main(argv)
            finally:
                os.chdir(old)
            self.assertEqual(os.listdir(tmp), [], "nothing may be created")
        return code, out.getvalue(), err.getvalue()

    def test_help_prints_usage_and_exits_zero(self) -> None:
        for argv in (["--help"], ["-h"]):
            code, out, _err = self.run_main(argv)
            self.assertEqual(code, 0)
            self.assertIn("usage: labelward", out)
            self.assertIn("LABELWARD_PORT", out)
            self.assertIn("8763", out)
            self.assertIn("LABELWARD_DB", out)

    def test_unknown_argument_refused_by_name(self) -> None:
        code, _out, err = self.run_main(["--bogus"])
        self.assertEqual(code, 2)
        self.assertIn("--bogus", err)
        self.assertIn("nothing was started", err)


if __name__ == "__main__":
    unittest.main()
