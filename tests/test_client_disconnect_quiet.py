"""A client that goes away mid-request is not a server error.

Closing the socket while the body is still arriving used to print a
BrokenPipeError / ConnectionResetError traceback on the server's
stderr when the handler answered the closed client, and a partial
body could be acted on as if it were whole. The disconnect is now
handled quietly by name, nothing from the partial request is saved,
and the screen keeps answering.
"""

import contextlib
import io
import socket
import struct
import time
import unittest

from tests.http_helper import HttpDay


class ClientDisconnectQuietTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store

    def rst_close(self, sock: socket.socket) -> None:
        # Close with RST, like a browser tab killed mid-upload,
        # instead of a polite FIN the reply might still slip past.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        sock.close()

    def test_held_body_socket_closed_mid_read_is_quiet(self) -> None:
        token = self.day.csrf()
        partial = f"name=GhostDisconnect&csrf_token={token}".encode()
        captured = io.StringIO()
        with contextlib.redirect_stderr(captured):
            sock = socket.create_connection(("127.0.0.1", self.day.port), timeout=5)
            sock.sendall(
                b"POST /labelers HTTP/1.1\r\n"
                + f"Host: 127.0.0.1:{self.day.port}\r\n".encode()
                + b"Content-Type: application/x-www-form-urlencoded\r\n"
                + f"Content-Length: {len(partial) + 500}\r\n".encode()
                + b"Connection: close\r\n\r\n"
                + partial
            )
            self.rst_close(sock)
            # A second client that vanishes mid-request-line.
            sock = socket.create_connection(("127.0.0.1", self.day.port), timeout=5)
            sock.sendall(b"GET /lab")
            self.rst_close(sock)
            time.sleep(0.8)
            status, _ = self.day.get("/")
            self.assertEqual(status, 200)
        noise = captured.getvalue()
        self.assertNotIn("Traceback", noise)
        self.assertNotIn("BrokenPipeError", noise)
        self.assertNotIn("ConnectionResetError", noise)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertNotIn("GhostDisconnect", names)
        # A well-formed post still works afterwards.
        status, _, location = self.day.post_form("/labelers", {"name": "BenDisconnect"})
        self.assertEqual(status, 303)
        if location is None:
            self.fail("well-formed post gave no redirect location")
        self.assertNotIn("err=", location)

    def test_incomplete_body_refused_by_name_nothing_saved(self) -> None:
        # Polite half-close after a partial body: the refusal
        # still reaches the client and names the shortfall.
        token = self.day.csrf()
        partial = f"name=HalfDisconnect&csrf_token={token}".encode()
        sock = socket.create_connection(("127.0.0.1", self.day.port), timeout=5)
        self.addCleanup(sock.close)
        sock.sendall(
            b"POST /labelers HTTP/1.1\r\n"
            + f"Host: 127.0.0.1:{self.day.port}\r\n".encode()
            + b"Content-Type: application/x-www-form-urlencoded\r\n"
            + f"Content-Length: {len(partial) + 500}\r\n".encode()
            + b"Connection: close\r\n\r\n"
            + partial
        )
        sock.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
        text = b"".join(chunks).decode("utf-8", "replace")
        self.assertIn(" 400 ", text.split("\r\n", 1)[0])
        self.assertIn("incomplete", text)
        self.assertIn("nothing was saved", text)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertNotIn("HalfDisconnect", names)


if __name__ == "__main__":
    unittest.main()
