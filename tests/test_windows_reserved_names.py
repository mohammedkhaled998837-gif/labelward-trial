"""No path in the repository uses a Windows reserved device name.

Windows refuses to create or check out files whose base name is a
reserved device name (CON, PRN, AUX, NUL, COM1-9, LPT1-9), with any
extension and in any letter case, and it also strips trailing dots
and spaces from file names. A repository containing such a path
cannot be cloned or opened on Windows at all, so the names are
forbidden here rather than discovered by the first Windows user.
"""

import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

_RESERVED = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)
_SKIP_DIRS = {".git", ".venv", "__pycache__"}


def reserved_violations(root: pathlib.Path) -> list[str]:
    """Return 'path: reason' for each Windows-unsafe path under root."""
    problems: list[str] = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in rel.parts):
            continue
        for part in rel.parts:
            if part != part.rstrip(". "):
                problems.append(
                    f"{rel}: component {part!r} ends with a dot or space, "
                    "which Windows strips"
                )
            base = part.split(".", 1)[0].rstrip(". ").upper()
            if base in _RESERVED:
                problems.append(
                    f"{rel}: component {part!r} is a Windows reserved device name"
                )
    return problems


class WindowsReservedNamesTest(unittest.TestCase):
    def test_repository_has_no_reserved_names(self) -> None:
        self.assertEqual(reserved_violations(ROOT), [])

    def test_reserved_names_are_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "fixtures").mkdir()
            for name in (
                "nul.csv",
                "CON.txt",
                "aux",
                "com1.json",
                "LPT9.md",
                "prn.",
                "trailing ",
            ):
                (root / "fixtures" / name).write_text("x", encoding="utf-8")
            (root / "fixtures" / "nul-byte.csv").write_text("x", encoding="utf-8")
            problems = reserved_violations(root)
        flagged = {problem.split(":")[0] for problem in problems}
        self.assertEqual(
            flagged,
            {
                "fixtures/nul.csv",
                "fixtures/CON.txt",
                "fixtures/aux",
                "fixtures/com1.json",
                "fixtures/LPT9.md",
                "fixtures/prn.",
                "fixtures/trailing ",
            },
        )


if __name__ == "__main__":
    unittest.main()
