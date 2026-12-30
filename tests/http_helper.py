import http.client
import re
import threading
import urllib.parse
from collections.abc import Mapping, Sequence

from labelward.store import Store
from labelward.web import make_server

FieldValue = str | Sequence[str]


class HttpDay:
    """Drive the real web screen over HTTP, like the QA lead would."""

    def __init__(self) -> None:
        self.store = Store(":memory:")
        self.server = make_server(self.store, "127.0.0.1", 0)
        self.port: int = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.store.close()

    def request(
        self,
        method: str,
        path: str,
        body: str | bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> tuple[int, bytes, str | None]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=body, headers=dict(headers or {}))
        response = conn.getresponse()
        raw = response.read()
        location = response.getheader("Location")
        conn.close()
        return response.status, raw, location

    def get(self, path: str) -> tuple[int, str]:
        status, raw, _ = self.request("GET", path)
        return status, raw.decode("utf-8")

    def csrf(self, path: str = "/labelers") -> str:
        _, page = self.get(path)
        match = re.search(r'name="csrf_token" value="([^"]+)"', page)
        assert match, f"no CSRF token on {path}"
        return match.group(1)

    def post_form(
        self,
        path: str,
        fields: Mapping[str, FieldValue],
        referer: str | None = None,
    ) -> tuple[int, str, str | None]:
        form: dict[str, FieldValue] = dict(fields)
        form.setdefault("csrf_token", self.csrf())
        body = urllib.parse.urlencode(form, doseq=True)
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": f"http://127.0.0.1:{self.port}",
            "Host": f"127.0.0.1:{self.port}",
        }
        if referer:
            headers["Referer"] = f"http://127.0.0.1:{self.port}{referer}"
        status, raw, location = self.request("POST", path, body, headers)
        return status, raw.decode("utf-8"), location

    def post_multipart(
        self,
        path: str,
        fields: Mapping[str, str],
        file_field: str,
        filename: str,
        raw_bytes: bytes,
    ) -> tuple[int, str, str | None]:
        form: dict[str, str] = dict(fields)
        form.setdefault("csrf_token", self.csrf("/import"))
        # The harness lead explicitly answers the project question:
        # No project, counted as Unassigned.
        form.setdefault("project_answer", "none")
        boundary = "labelward-test-boundary"
        chunks: list[bytes] = []
        for name, value in form.items():
            chunks.append(
                f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="{name}"\r\n\r\n{value}\r\n'.encode()
            )
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="{file_field}"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n".encode()
            + raw_bytes
            + b"\r\n"
        )
        chunks.append(f"--{boundary}--\r\n".encode())
        body = b"".join(chunks)
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Origin": f"http://127.0.0.1:{self.port}",
            "Host": f"127.0.0.1:{self.port}",
            "Referer": f"http://127.0.0.1:{self.port}/import",
        }
        status, raw, location = self.request("POST", path, body, headers)
        return status, raw.decode("utf-8"), location

    def follow(self, location: str | None) -> tuple[int, str]:
        if location is None:
            raise ValueError("no Location header to follow")
        return self.get(location)
