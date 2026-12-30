"""Published container port stays on localhost; bind inside stays 0.0.0.0."""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DockerPublish5783(unittest.TestCase):
    def test_compose_publishes_localhost_only(self) -> None:
        text = (ROOT / "docker-compose.yml").read_text()
        self.assertIn('"127.0.0.1:8763:8763"', text)
        self.assertNotIn('"8763:8763"', text)

    def test_readme_docker_run_publishes_localhost_only(self) -> None:
        text = (ROOT / "README.md").read_text()
        self.assertIn("docker run", text)
        self.assertIn("-p 127.0.0.1:8763:8763", text)
        self.assertNotIn("-p 8763:8763", text)

    def test_container_bind_and_outside_default(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text()
        self.assertIn("LABELWARD_HOST=0.0.0.0", dockerfile)
        main = (ROOT / "labelward/__main__.py").read_text()
        self.assertIn('os.environ.get("LABELWARD_HOST", "127.0.0.1")', main)


if __name__ == "__main__":
    unittest.main()
