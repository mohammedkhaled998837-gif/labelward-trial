"""Reads must refuse a foreign Host, like writes already do.

The local screen holds labeler names, final labels and reports.
Checking the Host header only on POST left every GET readable by a
page whose name resolves to 127.0.0.1 (DNS rebinding): the browser
sends that site's name in Host, so a non-local, missing or malformed
Host is refused by name with 403 before anything is read, on reads
and writes alike. Header-name and host-name case do not matter, and
the usual local spellings keep working.

A malformed Content-Length (not a plain non-negative number, or
sent twice with different values) is a named 400 instead of a
dropped connection, and a query parameter sent twice with
different values is refused by name instead of silently keeping
the first value; repeating the exact same value is unambiguous.
"""

import socket
import unittest
import urllib.parse

from tests.http_helper import HttpDay


class GetHost657Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store
        self.ana, _ = self.store.add_labeler("Ana666")

    def raw(self, request_bytes: bytes) -> tuple[int, str]:
        with socket.create_connection(("127.0.0.1", self.day.port), timeout=10) as sock:
            sock.sendall(request_bytes)
            chunks = []
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
        text = b"".join(chunks).decode("utf-8", "replace")
        status = int(text.split(" ", 2)[1])
        return status, text

    def raw_get(self, path: str, host_lines: list[str]) -> tuple[int, str]:
        lines = [f"GET {path} HTTP/1.1"] + host_lines + ["Connection: close", "", ""]
        return self.raw("\r\n".join(lines).encode("utf-8"))

    def test_foreign_host_get_refused_named_no_data_no_token(self) -> None:
        for path in ("/", "/labelers", "/month/report.json", "/health"):
            status, body = self.raw_get(path, ["Host: evil666.example"])
            self.assertEqual(status, 403, path)
            self.assertIn("evil666.example", body)
            self.assertNotIn("Ana666", body)
            self.assertNotIn("csrf_token", body)

    def test_missing_and_malformed_host_get_refused(self) -> None:
        for host_lines in (
            [],
            ["Host:"],
            ["Host: 127.0.0.1:8763@evil666.example"],
            ["Host: localhost.evil666.example"],
            ["Host: [::1]evil666.example"],
            ["Host: 127.0.0.1:notaport"],
            ["hOsT: evil666.example"],
            ["Host: evil666.example", f"Host: 127.0.0.1:{self.day.port}"],
            [f"Host: 127.0.0.1:{self.day.port}", "Host: evil666.example"],
        ):
            status, body = self.raw_get("/labelers", host_lines)
            self.assertEqual(status, 403, host_lines)
            self.assertNotIn("Ana666", body)

    def test_local_host_spellings_and_case_still_read(self) -> None:
        for host in (
            f"127.0.0.1:{self.day.port}",
            f"LOCALHOST:{self.day.port}",
            f"LocalHost:{self.day.port}",
            f"[::1]:{self.day.port}",
            "localhost",
        ):
            status, body = self.raw_get("/labelers", [f"hOsT: {host}"])
            self.assertEqual(status, 200, host)
            self.assertIn("Ana666", body)

    def test_crafted_at_host_post_refused_nothing_saved(self) -> None:
        token = self.day.csrf()
        body = urllib.parse.urlencode({"csrf_token": token, "name": "Mallory666"})
        crafted = f"127.0.0.1:{self.day.port}@evil666.example"
        status, raw, _ = self.day.request(
            "POST",
            "/labelers",
            body,
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": crafted,
                "Origin": f"http://{crafted}",
            },
        )
        self.assertEqual(status, 403)
        self.assertIn("evil666.example", raw.decode("utf-8"))
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertNotIn("Mallory666", names)

    def raw_post(self, header_lines: list[str], body: bytes = b"") -> tuple[int, str]:
        lines = (
            [
                "POST /labelers HTTP/1.1",
                f"Host: 127.0.0.1:{self.day.port}",
                "Content-Type: application/x-www-form-urlencoded",
                "Connection: close",
            ]
            + header_lines
            + ["", ""]
        )
        return self.raw("\r\n".join(lines).encode("utf-8") + body)

    def test_malformed_content_length_named_400(self) -> None:
        for value in ("abc666", "1.5", "-5", "+5", "9" * 5000):
            status, body = self.raw_post([f"Content-Length: {value}"])
            self.assertEqual(status, 400, value[:20])
            self.assertIn("Content-Length", body)
        # A superscript two as a raw header byte: isdigit() says
        # yes, int() raises; it must still be a named 400.
        status, body = self.raw(
            b"POST /labelers HTTP/1.1\r\n"
            b"Host: 127.0.0.1\r\nConnection: close\r\n"
            b"Content-Length: \xb2\r\n\r\n"
        )
        self.assertEqual(status, 400)
        self.assertIn("Content-Length", body)
        status, body = self.raw_post(
            ["Content-Length: 5", "Content-Length: 6"], b"12345"
        )
        self.assertEqual(status, 400)
        self.assertIn("Content-Length", body)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertEqual(names, ["Ana666"])
        # A well-formed post still works afterwards.
        status, _, location = self.day.post_form("/labelers", {"name": "Ben666"})
        self.assertEqual(status, 303)
        if location is None:
            self.fail("well-formed post returned no Location")
        self.assertNotIn("err=", location)

    def test_duplicate_query_different_values_refused_named(self) -> None:
        status, raw, _ = self.day.request(
            "GET",
            "/month?start=2042-06-01&start=2099-01-01&end=2042-06-30&end=2099-01-31",
        )
        body = raw.decode("utf-8")
        self.assertEqual(status, 400)
        for named in (
            "start",
            "2042-06-01",
            "2099-01-01",
            "end",
            "2042-06-30",
            "2099-01-31",
        ):
            self.assertIn(named, body)
        # Blank against a value is a conflict too.
        status, raw, _ = self.day.request("GET", "/month?start=&start=2042-06-01")
        self.assertEqual(status, 400)
        self.assertIn("start", raw.decode("utf-8"))
        # The exact same value twice is unambiguous.
        status, _, _ = self.day.request(
            "GET", "/month?start=2042-06-01&start=2042-06-01"
        )
        self.assertEqual(status, 200)

    def test_duplicate_query_post_refused_and_host_first(self) -> None:
        status, body, _ = self.day.post_form("/labelers?x=1&x=2", {"name": "Dup666"})
        self.assertEqual(status, 400)
        self.assertIn("x", body)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertNotIn("Dup666", names)
        # Foreign Host is refused before the query is judged.
        status, body = self.raw_get(
            "/month?start=2042-06-01&start=2099-01-01", ["Host: evil666.example"]
        )
        self.assertEqual(status, 403)
        self.assertIn("evil666.example", body)


if __name__ == "__main__":
    unittest.main()
