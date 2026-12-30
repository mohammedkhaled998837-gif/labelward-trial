"""HTTP request security checks: host, origin, duplicate fields, ids."""

import re
import secrets
from email.message import Message
from io import BufferedIOBase
from types import TracebackType
from typing import TYPE_CHECKING, Protocol
from urllib.parse import parse_qsl, unquote, urlparse

from .observability import Metrics

Fields = dict[str, list[str]]


Files = dict[str, tuple[str, bytes]]


class _Lock(Protocol):
    """The app lock surface: a plain context manager."""

    def __enter__(self) -> bool: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...


class _Store(Protocol):
    """The store surface the HTTP plumbing uses after a failure."""

    def rollback_unfinished_transaction(self) -> None: ...


class _App(Protocol):
    """The app surface the HTTP plumbing uses (App in web.py)."""

    host: str
    csrf_token: str
    lock: _Lock
    metrics: Metrics

    # Read-only: App holds the real Store, which satisfies this
    # narrower surface; GET routing declares the same read-only
    # property with its wider store surface.
    @property
    def store(self) -> _Store: ...

    def page(
        self,
        title: str,
        body: str,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes: ...


MAX_BODY_BYTES = 64 * 1024 * 1024


class HandlerHttpSecurityMixin:
    # Set by make_handler/BaseHTTPRequestHandler in web.py; declared
    # here so the mixin's own contract is checked instead of assumed.
    app: _App
    path: str
    command: str
    headers: Message
    rfile: BufferedIOBase
    wfile: BufferedIOBase
    close_connection: bool
    _started: float

    if TYPE_CHECKING:
        # Provided by BaseHTTPRequestHandler and the sibling mixins
        # in the Handler MRO.
        def send_response(self, code: int, message: str | None = None) -> None: ...

        def send_header(self, keyword: str, value: str) -> None: ...

        def end_headers(self) -> None: ...

        def _get(self) -> None: ...

        def _post(
            self, fields: Fields, files: Files
        ) -> str | tuple[int, str | bytes]: ...

    def _allowed_host(self, host_header: str | None) -> bool:
        # Strict host[:port] parsing: a crafted value such as
        # "127.0.0.1:8763@evil.example" names evil.example, not
        # this screen, and must not parse as local. Only the
        # local spellings (any letter case) are allowed.
        if not host_header:
            return False
        value = host_header.strip()
        if not value or value != host_header or any(c in value for c in "@\\/ \t\r\n"):
            return False
        if value.startswith("["):
            match = re.fullmatch(r"\[([^\]]+)\](?::(\d+))?", value)
            if not match:
                return False
            hostname = match.group(1).lower()
        else:
            if value.count(":") > 1:
                return False
            hostname, colon, port = value.partition(":")
            if colon and not (port.isascii() and port.isdigit()):
                return False
            hostname = hostname.lower()
        return hostname in ("127.0.0.1", "localhost", "::1", self.app.host.lower())

    def _host_error(self) -> str | None:
        # Every request, read or write: a page whose name
        # resolves to this machine (DNS rebinding) sends its
        # own name in Host, so a non-local, missing, malformed
        # or repeated Host is refused before anything is read
        # or saved.
        hosts = self.headers.get_all("Host") or []
        if len(hosts) == 1 and self._allowed_host(hosts[0]):
            return None
        if not hosts:
            shown = "(missing)"
        else:
            shown = ", ".join(h if len(h) <= 80 else h[:80] + "..." for h in hosts)
        return (
            "Request refused. The Host "
            f"{shown!r} is not this Labelward screen, so "
            "nothing was read or saved. Open Labelward "
            "directly at its local address."
        )

    def _check_post_security(self, fields: Fields) -> str | None:
        host_error = self._host_error()
        if host_error:
            return host_error
        origin = self.headers.get("Origin")
        if origin:
            parsed = urlparse(origin)
            if not self._allowed_host(parsed.netloc):
                return (
                    "Request refused. This form was submitted from a different "
                    "site or host than this Labelward screen, so nothing "
                    "was saved. Open Labelward directly and submit the "
                    "form from its own screen."
                )
            if parsed.netloc.lower() != (self.headers.get("Host") or "").lower():
                return (
                    "Request refused. This form was submitted from a different "
                    "site or host than this Labelward screen, so nothing "
                    "was saved. Open Labelward directly and submit the "
                    "form from its own screen."
                )
        token = (fields.get("csrf_token") or [""])[0]
        if not secrets.compare_digest(token, self.app.csrf_token):
            return (
                "Request refused. This form is missing its security token "
                "(or the token is stale), so nothing was saved. "
                "Reload the screen and submit the form again from "
                "the fresh page."
            )
        return None

    def _duplicate_field_error(
        self, fields: Fields, files: Files, duplicate_files: list[str]
    ) -> str | None:
        # One field sent twice with different values is ambiguous:
        # taking the first (or last) value would silently drop
        # the other, so the whole POST is refused naming every
        # repeated field. An exact repeat is not ambiguous. The
        # assignment forms' labeler_id checkboxes (batch assign
        # and gold assign) are the legitimately multi-value
        # field, and only there.
        path = unquote(urlparse(self.path).path)
        multi = (
            {"labeler_id"}
            if re.fullmatch(r"/batch/\d+/(?:assign|gold/assign)", path)
            else set()
        )
        problems: list[str] = []
        for name, values in fields.items():
            if name in multi:
                continue
            distinct = list(dict.fromkeys(values))
            if len(distinct) > 1:
                if name == "csrf_token":
                    problems.append("csrf_token (values not shown)")
                else:
                    shown = " / ".join(
                        repr(v if len(v) <= 80 else v[:80] + "...") for v in distinct
                    )
                    problems.append(f"{name} ({shown})")
        for name in duplicate_files:
            problems.append(
                f"{name} (sent as a file more than once with "
                "different filename or content)"
            )
        for name in files:
            if name in fields:
                problems.append(f"{name} (sent as both a field and a file)")
        if not problems:
            return None
        return (
            "Request refused. These form fields arrived more "
            "than once with different values, so it is not "
            "clear which value was meant: "
            + "; ".join(problems)
            + "; nothing was saved. Submit the form once "
            "with one value per field."
        )

    def _duplicate_query_error(self) -> str | None:
        # One link parameter sent twice with different values
        # is ambiguous, like a duplicate form field: keeping
        # the first would silently drop the other. The exact
        # same value twice is not ambiguous.
        pairs = parse_qsl(urlparse(self.path).query, keep_blank_values=True)
        # The cost-per-task screen's statement checkboxes are the
        # one legitimately multi-value link parameter, and only
        # there: each value names a selected wage statement.
        path = unquote(urlparse(self.path).path)
        multi = (
            {"statement"}
            if re.fullmatch(r"/batch/\d+/cost-per-task(?:\.csv|/print)?", path)
            else set()
        )
        by_name: dict[str, list[str]] = {}
        for name, value in pairs:
            by_name.setdefault(name, []).append(value)
        problems: list[str] = []
        for name, values in by_name.items():
            if name in multi:
                continue
            distinct = list(dict.fromkeys(values))
            if len(distinct) > 1:
                shown = " / ".join(
                    repr(v if len(v) <= 80 else v[:80] + "...") for v in distinct
                )
                problems.append(f"{name} ({shown})")
        if not problems:
            return None
        return (
            "Request refused. These link parameters "
            "arrived more than once with different values, "
            "so it is not clear which value was meant: "
            + "; ".join(problems)
            + "; nothing was read or saved. Open the link "
            "with one value per parameter."
        )

    def _content_length(
        self,
    ) -> tuple[int, None, None] | tuple[None, str, int]:
        # Returns (length, error, status). A malformed or repeated
        # Content-Length is a named refusal, never a dropped
        # connection; a plain length over the stated cap is a
        # named 413 before any of the body is read.
        values = self.headers.get_all("Content-Length") or []
        if not values:
            return 0, None, None
        distinct = list(dict.fromkeys(v.strip() for v in values))
        shown = ", ".join(v if len(v) <= 80 else v[:80] + "..." for v in distinct)
        if len(distinct) > 1:
            return (
                None,
                (
                    "Request refused. Content-Length arrived more "
                    f"than once with different values ({shown}), "
                    "so nothing was saved."
                ),
                400,
            )
        value = distinct[0]
        # isdigit() alone accepts characters int() rejects
        # (e.g. a superscript two sent as a raw header byte),
        # which would drop the connection instead of refusing.
        if not (value.isascii() and value.isdigit()) or len(value) > 18:
            return (
                None,
                (
                    "Request refused. Content-Length "
                    f"{shown!r} is not a plain non-negative "
                    "number, so nothing was saved."
                ),
                400,
            )
        length = int(value)
        if length > MAX_BODY_BYTES:
            return (
                None,
                (
                    "Request refused. Content-Length "
                    f"{shown} is over the 64 MiB limit for one "
                    "submission, so nothing was read or saved. "
                    "Split the file or remove what is not "
                    "needed, then upload again."
                ),
                413,
            )
        return length, None, None

    def _path_id_error(self) -> str | None:
        # Every id in an address is a plain whole number the
        # program itself wrote. Checked as text before routing
        # converts it: thousands of digits would trip int()'s
        # conversion limit and answer 500, a value past the
        # database's int64 cannot exist, and non-ASCII digits
        # are not the spelling the program writes. All three
        # are a named 404, and the giant id is not echoed whole.
        path = unquote(urlparse(self.path).path)
        for segment in path.split("/"):
            match = re.fullmatch(r"(\d+)(?:\.(?:md|json|csv))?", segment)
            if not match:
                continue
            digits = match.group(1)
            if (
                not digits.isascii()
                or len(digits) > 19
                or (len(digits) == 19 and digits > "9223372036854775807")
            ):
                shown = segment if len(segment) <= 80 else segment[:80] + "..."
                return (
                    "Not found. The id "
                    f"{shown!r} in this address is not a plain "
                    "whole-number id this program can hold, so "
                    "nothing was read or saved. Open the record "
                    "from its own screen."
                )
        return None
