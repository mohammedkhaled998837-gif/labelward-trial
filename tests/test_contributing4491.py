import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ContributingTest(unittest.TestCase):
    def test_contributing_names_the_real_setup_and_gates(self) -> None:
        text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for needle in (
            "Python 3.10",
            "requirements-dev.lock",
            "requirements.lock",
            "python -m unittest discover -s tests -t .",
            "ruff check labelward tests fixtures/scale/make_scale.py",
            "ruff format --check labelward tests fixtures/scale/make_scale.py",
            "mypy --strict labelward",
            "pylint --disable=all --enable=duplicate-code labelward",
            "pip-audit -r requirements-dev.lock -r requirements.lock",
            "worked example",
            "undefined",
        ):
            self.assertIn(needle, text)
        # No container setup is offered, so none may be promised.
        self.assertNotIn("devcontainer", text.lower())
        self.assertFalse((ROOT / ".devcontainer").exists())


if __name__ == "__main__":
    unittest.main()
