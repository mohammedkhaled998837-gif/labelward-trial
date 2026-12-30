"""Unexpected errors are logged with place and cause (sheet 5785).

Optional error tracking is off unless LABELWARD_ERROR_TRACKING_URL
names an http(s) endpoint, and what it sends carries no personal
data: no exception message, no query string, no form contents.
"""

import io
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tests.http_helper import HttpDay

PERSONAL = "Mona-Secret-5785"


def _records(stream: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


class UnexpectedError5785Test(unittest.TestCase):
    def test_get_500_is_logged_with_place_and_cause(self) -> None:
        from labelward.observability import configure_logging
        from labelward.web_get import HandlerGetMixin

        stream = io.StringIO()
        configure_logging(stream)

        def boom(_self: object) -> None:
            raise RuntimeError(f"disk exploded for {PERSONAL}")

        day = HttpDay()
        try:
            with (
                mock.patch.object(HandlerGetMixin, "_get", boom),
                mock.patch.dict(os.environ, {}, clear=False),
            ):
                os.environ.pop("LABELWARD_ERROR_TRACKING_URL", None)
                status, _ = day.get(f"/health?note={PERSONAL}")
        finally:
            day.close()
        self.assertEqual(status, 500)
        errors = [r for r in _records(stream) if r["event"] == "unexpected_error"]
        self.assertEqual(len(errors), 1, stream.getvalue())
        record = errors[0]
        self.assertEqual(record["level"], "error")
        self.assertEqual(record["method"], "GET")
        self.assertEqual(record["route"], "/health")
        self.assertEqual(record["error_type"], "RuntimeError")
        self.assertIn("disk exploded", str(record["error"]))
        # Place: the deepest frame, this file's boom(), by name.
        self.assertIn("test_unexpected_error5785.py", str(record["place"]))
        self.assertIn("boom", str(record["place"]))

    def test_tracking_off_by_default_sends_nothing(self) -> None:
        from labelward import observability

        stream = io.StringIO()
        observability.configure_logging(stream)
        try:
            raise ValueError(f"bad row for {PERSONAL}")
        except ValueError as exc:
            with (
                mock.patch.dict(os.environ, {}, clear=False),
                mock.patch("urllib.request.urlopen") as urlopen,
            ):
                os.environ.pop("LABELWARD_ERROR_TRACKING_URL", None)
                observability.log_unexpected_error(exc, "POST", "/batch/{id}/assign")
        urlopen.assert_not_called()
        errors = [r for r in _records(stream) if r["event"] == "unexpected_error"]
        self.assertEqual(len(errors), 1)

    def test_tracking_sends_no_personal_data_when_enabled(self) -> None:
        from labelward import observability

        received: list[bytes] = []

        class Hook(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                received.append(self.rfile.read(length))
                self.send_response(204)
                self.end_headers()

            def log_message(self, format: str, *args: object) -> None:
                pass

        hook = HTTPServer(("127.0.0.1", 0), Hook)
        thread = threading.Thread(target=hook.serve_forever, daemon=True)
        thread.start()
        stream = io.StringIO()
        observability.configure_logging(stream)
        try:
            try:
                raise ValueError(f"bad row for {PERSONAL}")
            except ValueError as exc:
                url = f"http://127.0.0.1:{hook.server_address[1]}/hook"
                with mock.patch.dict(os.environ, {"LABELWARD_ERROR_TRACKING_URL": url}):
                    observability.log_unexpected_error(
                        exc, "POST", "/batch/{id}/assign"
                    )
            # Sending must not hold the screen up: it runs aside, so
            # wait for the hook to receive it.
            for _ in range(100):
                if received:
                    break
                threading.Event().wait(0.05)
        finally:
            hook.shutdown()
            hook.server_close()
        self.assertEqual(len(received), 1)
        payload = json.loads(received[0])
        self.assertEqual(payload["event"], "unexpected_error")
        self.assertEqual(payload["error_type"], "ValueError")
        self.assertEqual(payload["method"], "POST")
        self.assertEqual(payload["route"], "/batch/{id}/assign")
        self.assertIn("test_unexpected_error5785.py", payload["place"])
        self.assertNotIn(PERSONAL, received[0].decode("utf-8"))
        self.assertNotIn("bad row", received[0].decode("utf-8"))

    def test_tracking_ignores_non_http_url(self) -> None:
        from labelward import observability

        stream = io.StringIO()
        observability.configure_logging(stream)
        try:
            raise ValueError("bad row")
        except ValueError as exc:
            with (
                mock.patch.dict(
                    os.environ,
                    {"LABELWARD_ERROR_TRACKING_URL": "file:///etc/passwd"},
                ),
                mock.patch("urllib.request.urlopen") as urlopen,
            ):
                observability.log_unexpected_error(exc, "GET", "/health")
        urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
