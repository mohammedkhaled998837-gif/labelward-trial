"""The repository contains the product only.

No personal attribution outside the licence/metadata files, and no
internal working notes: those live outside the repository. Rules in
the code and docs stand on their source or the user's need.
"""

import pathlib
import re
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Built dynamically so this file does not itself contain the strings
# it forbids.
_PERSON = "Kha" + "led"
_PERSON_AR = "".join(map(chr, (0x62E, 0x627, 0x644, 0x62F)))
_NAME_RE = re.compile(_PERSON + "|" + _PERSON_AR, re.IGNORECASE)
_NAME_ALLOWED = {"LICENSE", "pyproject.toml"}
_DOCS_ALLOWED = {
    "adjudication.md",
    "agreement-measures.md",
    "agreement.md",
    "assign.md",
    "backup.md",
    "balance-fairness.md",
    "batch-compare.md",
    "batch-sheets.md",
    "corrections.md",
    "deliver.md",
    "errors.md",
    "forecast.md",
    "formats.md",
    "gold.md",
    "handover.md",
    "import.md",
    "instructions.md",
    "issued.md",
    "month.md",
    "payout.md",
    "projects-archive.md",
    "questions.md",
    "quiz.md",
    "review-queues.md",
    "rework.md",
    "safety.md",
    "sample.md",
    "sources.md",
    "split.md",
    "tests.md",
    "throughput.md",
    "undo.md",
    "user-day.md",
    "wages.md",
    "workload.md",
}
_PHRASE_WORDS = (
    ("review", "report"),
    ("review", "checklist"),
    ("breaker", "report"),
    ("hand", "calculation"),
    ("hand", "counted"),
    ("hand", "checked"),
    ("hand", "computed"),
    ("hand", "derived"),
    ("day", "run", "plan"),
    ("day", "run", "report"),
    ("month", "run", "report"),
    ("quarter", "paper"),
    ("undo", "correct", "checklist"),
    ("metrics", "verification"),
    ("scale", "measurement"),
    ("year", "coverage"),
    ("month", "depth"),
    ("depth", "item"),
    ("six", "bug", "rule"),
    ("bundle", "gate"),
    ("full", "gate"),
    ("task", "sheet"),
    ("annual", "review"),
    ("ui", "copy"),
)
_PHRASES = tuple(" ".join(words) for words in _PHRASE_WORDS)
_SKIP_DIRS = {".git", ".venv", "__pycache__"}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("-", " ").replace("_", " "))


def _read_text(path: pathlib.Path) -> str | None:
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        if path.suffix.lower() in {".csv", ".txt", ".md"}:
            # Arabic spreadsheets may arrive in Windows-1256.
            return data.decode("cp1256", errors="replace")
        return None  # binary file: not prose, skip


def find_violations(root: pathlib.Path) -> list[str]:
    """Return a list of 'path: problem' strings under root."""
    problems = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in rel.parts):
            continue
        if path.is_dir():
            continue
        if rel.parts[0] == "docs" and path.name not in _DOCS_ALLOWED:
            problems.append(f"{rel}: not user/programmer documentation")
        normalized_name = _normalize(str(rel))
        for phrase in _PHRASES:
            if phrase in normalized_name:
                problems.append(f"{rel}: internal-note file name")
                break
        text = _read_text(path)
        if text is None:
            continue
        if path.name not in _NAME_ALLOWED and _NAME_RE.search(text):
            problems.append(f"{rel}: personal name outside licence/metadata")
        normalized = _normalize(text)
        for phrase in _PHRASES:
            if phrase in normalized:
                problems.append(f"{rel}: internal-note phrase {phrase!r}")
    return problems


class ProductOnlyTest(unittest.TestCase):
    def test_repository_is_product_only(self) -> None:
        self.assertEqual(find_violations(ROOT), [])

    def test_scanner_catches_planted_samples(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "notes.md").write_text(
                "Rule by " + _PERSON + ".\n", encoding="utf-8"
            )
            (root / "actor.txt").write_text(_PERSON_AR + "\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "sources.md").write_text("Sources.\n", encoding="utf-8")
            (root / "docs" / "extra.md").write_text(
                "The " + " ".join(_PHRASE_WORDS[0]) + ".\n", encoding="utf-8"
            )
            (root / "LICENSE").write_text(_PERSON + "\n", encoding="utf-8")
            problems = find_violations(root)
        joined = "\n".join(problems)
        self.assertIn("notes.md", joined)
        self.assertIn("actor.txt", joined)
        self.assertIn("extra.md", joined)
        self.assertNotIn("LICENSE", joined)
        self.assertNotIn("sources.md", joined)


if __name__ == "__main__":
    unittest.main()
