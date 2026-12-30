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

    def test_editorconfig_matches_ruff_and_keeps_fixtures(self) -> None:
        text = (ROOT / ".editorconfig").read_text()
        pyproject = (ROOT / "pyproject.toml").read_text()
        # Same line length ruff enforces, so editors wrap where CI checks.
        self.assertIn("line-length = 88", pyproject)
        self.assertIn("max_line_length = 88", text)
        self.assertIn("indent_size = 4", text)
        # Byte-exact import fixtures stay untouched by editors.
        self.assertIn("[fixtures/import-bugs/*.csv]", text)
        self.assertIn("end_of_line = unset", text)

    def test_ci_release_job_builds_and_installs_wheel(self) -> None:
        ci = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("\n  release:\n", ci)
        self.assertIn("needs: [checks, install, tests]", ci)
        self.assertIn("python -m pip wheel . --no-deps --wheel-dir dist", ci)
        # Pinned by full hash with its version, like every other action.
        self.assertIn(
            "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2",
            ci,
        )
        self.assertIn("labelward-release-venv", ci)
        self.assertIn('grep -q "Labelward"', ci)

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
