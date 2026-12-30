"""Structured logging, metrics, and the runtime lockfile agree."""

import io
import json
import re
import unittest
from pathlib import Path

from tests.http_helper import HttpDay

ROOT = Path(__file__).resolve().parent.parent


class Observability1285Test(unittest.TestCase):
    def test_request_log_is_json_without_query_or_form_contents(self) -> None:
        from labelward.observability import configure_logging

        stream = io.StringIO()
        configure_logging(stream)
        day = HttpDay()
        try:
            status, _ = day.get("/health?note=secret1285")
            self.assertEqual(status, 200)
        finally:
            day.close()
        lines = [line for line in stream.getvalue().splitlines() if line.strip()]
        self.assertTrue(lines, "no structured log line was written")
        record = json.loads(lines[-1])
        self.assertEqual(record["event"], "request")
        self.assertEqual(record["level"], "info")
        self.assertIn("timestamp", record)
        self.assertEqual(record["method"], "GET")
        self.assertEqual(record["route"], "/health")
        self.assertEqual(record["status"], 200)
        self.assertGreaterEqual(record["duration_ms"], 0)
        self.assertNotIn("secret1285", stream.getvalue())

    def test_made_up_action_word_is_not_logged_or_labelled(self) -> None:
        from labelward.observability import route_template

        self.assertEqual(route_template("/batch/1/mona-sameh"), "/batch/{id}/{action}")
        self.assertEqual(route_template("/item/2/karim"), "/item/{id}/{action}")

    def test_metrics_endpoint_counts_real_requests(self) -> None:
        day = HttpDay()
        try:
            self.assertEqual(day.get("/health")[0], 200)
            self.assertEqual(day.get("/health")[0], 200)
            status, body = day.get("/metrics")
        finally:
            day.close()
        self.assertEqual(status, 200)
        self.assertIn("# TYPE labelward_http_requests_total counter", body)
        self.assertRegex(
            body,
            r'labelward_http_requests_total\{[^}]*route="/health"[^}]*\} 2\.0',
        )
        self.assertIn("# TYPE labelward_http_request_duration_seconds histogram", body)
        self.assertRegex(
            body,
            r"labelward_http_request_duration_seconds_count\{[^}]*"
            r'route="/health"[^}]*\} 2\.0',
        )

    def test_runtime_pins_match_lockfiles(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        requirements = (ROOT / "requirements.lock").read_text(encoding="utf-8")
        uv_lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
        for name in ("structlog", "prometheus-client"):
            pin = re.search(rf'"{name}==([0-9][^"]*)"', pyproject)
            if pin is None:
                self.fail(f"{name} is not pinned in pyproject.toml")
            self.assertIn(f"{name}=={pin.group(1)}", requirements)
            self.assertIn(f'name = "{name}"', uv_lock)
            self.assertIn(f'version = "{pin.group(1)}"', uv_lock)


if __name__ == "__main__":
    unittest.main()
