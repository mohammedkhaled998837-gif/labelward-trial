"""Guard: README gives Windows setup commands beside the Unix ones."""

from __future__ import annotations

import unittest
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"


class ReadmeWindowsCommands(unittest.TestCase):
    def test_windows_commands_present_in_order(self) -> None:
        text = README.read_text(encoding="utf-8")
        windows = [
            "py -3.12 -m venv .venv",
            r".venv\Scripts\pip install -r requirements.lock",
            r".venv\Scripts\python -m labelward",
        ]
        positions = []
        for command in windows:
            self.assertIn(command, text)
            positions.append(text.index(command))
        self.assertEqual(positions, sorted(positions))

    def test_unix_commands_stay(self) -> None:
        text = README.read_text(encoding="utf-8")
        self.assertIn("python3 -m pip install .", text)
        self.assertIn("python3 -m labelward", text)

    def test_workday_accepts_singles_before_ten_finals(self) -> None:
        # Hand check: 3 agreed + 1 adjudicated = 4 finals; the other
        # 6 tasks are single-labeled, so 4 + 6 accepted singles = 10.
        text = " ".join(README.read_text(encoding="utf-8").split())
        steps = [
            "3 agreed and 1 adjudicated make 4 finals",
            "accepts the 6 single labels as final",
            "then 10 finals stand",
        ]
        positions = []
        for step in steps:
            self.assertIn(step, text)
            positions.append(text.index(step))
        self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()
