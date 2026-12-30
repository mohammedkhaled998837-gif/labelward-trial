"""Hygiene files: container, env example, dependabot, lockfile."""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Hygiene1262(unittest.TestCase):
    def test_dockerfile_nonroot_healthcheck(self) -> None:
        text = (ROOT / "Dockerfile").read_text()
        self.assertIn("USER labelward", text)
        self.assertIn("/health", text)
        self.assertIn("8763", text)

    def test_env_example_matches_program(self) -> None:
        env = (ROOT / ".env.example").read_text()
        main = (ROOT / "labelward/__main__.py").read_text()
        for name in ("LABELWARD_HOST", "LABELWARD_PORT", "LABELWARD_DB"):
            self.assertIn(name + "=", env)
            self.assertIn(name, main)

    def test_dependabot_and_lockfile_and_gitignore(self) -> None:
        dep = (ROOT / ".github/dependabot.yml").read_text()
        self.assertIn("package-ecosystem: pip", dep)
        self.assertIn("package-ecosystem: github-actions", dep)
        lock = (ROOT / "uv.lock").read_text()
        self.assertIn('name = "labelward"', lock)
        ignore = (ROOT / ".gitignore").read_text()
        self.assertIn("build/", ignore)
        self.assertIn("*.egg-info/", ignore)


if __name__ == "__main__":
    unittest.main()
