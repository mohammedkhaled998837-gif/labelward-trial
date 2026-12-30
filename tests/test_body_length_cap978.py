"""An absurd Content-Length must not freeze or crash the screen.

A plain but enormous Content-Length used to pass the header check,
then the body read inside the app lock either raised MemoryError
with an empty response or blocked holding the lock, so even a GET
timed out while the socket stayed open. A body over the stated
64 MiB cap is now refused by name with 413 before any of it is
read, and a body still arriving is read outside the lock, so the
rest of the screen keeps answering.
"""

import socket
import unittest

from tests.http_helper import HttpDay

CAP = 64 * 1024 * 1024


class BodyLengthCap978Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store

    def raw_post_headers(
        self, length: int, partial: bytes = b"name=Partial978"
    ) -> socket.socket:
        sock = socket.create_connection(("127.0.0.1", self.day.port), timeout=5)
        self.addCleanup(sock.close)
        sock.sendall(
            b"POST /labelers HTTP/1.1\r\n"
            + f"Host: 127.0.0.1:{self.day.port}\r\n".encode()
            + b"Content-Type: application/x-www-form-urlencoded\r\n"
            + f"Content-Length: {length}\r\n".encode()
            + b"Connection: close\r\n\r\n"
            + partial
        )
        return sock

    def read_response(self, sock: socket.socket) -> tuple[int, str]:
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
        text = b"".join(chunks).decode("utf-8", "replace")
        status = int(text.split(" ", 2)[1]) if text else 0
        return status, text

    def test_over_cap_content_length_refused_413_before_read(self) -> None:
        for length in (CAP + 1, 100_000_000, 999_999_999_999_999_999):
            sock = self.raw_post_headers(length)
            status, body = self.read_response(sock)
            self.assertEqual(status, 413, length)
            self.assertIn("Content-Length", body)
            self.assertIn("64", body)
            self.assertIn("nothing was read or saved", body)
            sock.close()
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertNotIn("Partial978", names)
        # A well-formed post still works afterwards.
        status, _, location = self.day.post_form("/labelers", {"name": "Ben978"})
        self.assertEqual(status, 303)
        if location is None:
            self.fail("well-formed post gave no redirect location")
        self.assertNotIn("err=", location)

    def test_slow_body_does_not_freeze_get(self) -> None:
        # A body under the cap that is still arriving must not hold
        # the app lock: the rest of the screen keeps answering.
        sock = self.raw_post_headers(1000)
        try:
            status, _ = self.day.get("/")
            self.assertEqual(status, 200)
        finally:
            sock.close()


if __name__ == "__main__":
    unittest.main()
