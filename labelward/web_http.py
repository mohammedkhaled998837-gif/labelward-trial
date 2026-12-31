"""HTTP handler plumbing split from web.py; behavior unchanged."""

import re
import secrets
import time
from collections.abc import Mapping
from urllib.parse import parse_qs, quote, unquote, urlparse

from .observability import log_request, log_unexpected_error, route_template
from .pages.common import parse_multipart
from .store_common import StoreError
from .web_http_security import MAX_BODY_BYTES as MAX_BODY_BYTES
from .web_http_security import Fields as Fields
from .web_http_security import Files as Files
from .web_http_security import HandlerHttpSecurityMixin
from .web_http_security import _App as _App
from .web_http_security import _Lock as _Lock

# Largest request body the screen accepts, stated in the README.
# Sized for real import files; anything larger is refused by name
# before a byte of it is read, instead of being read into memory
# (or waited on) without limit.


class HandlerHttpMixin(HandlerHttpSecurityMixin):
    # Set by make_handler/BaseHTTPRequestHandler in web.py; declared
    # here so the mixin's own contract is checked instead of assumed.

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _send(
        self,
        status: int,
        body: str | bytes,
        content_type: str = "text/html; charset=utf-8",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        route = route_template(unquote(urlparse(self.path).path))
        started: float = getattr(self, "_started", time.monotonic())
        seconds = log_request(self.command, route, status, started)
        self.app.metrics.observe(self.command, route, status, seconds)
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            # The client went away before the reply finished
            # (tab closed, upload abandoned). That is the
            # client's choice, not a server error: end this
            # connection quietly instead of printing a
            # BrokenPipeError traceback on the server's stderr.
            self.close_connection = True

    def _redirect(self, location: str) -> None:
        self._send(303, b"", headers={"Location": location})

    def _refuse(self, status: int, error: str) -> None:
        self.close_connection = True
        return self._send(
            status,
            self.app.page("Rejected", "", error=error),
            headers={"Connection": "close"},
        )

    def do_GET(self) -> None:
        self._started = time.monotonic()
        host_error = self._host_error()
        if host_error:
            return self._refuse(403, host_error)
        query_error = self._duplicate_query_error()
        if query_error:
            return self._send(400, self.app.page("Bad request", "", error=query_error))
        id_error = self._path_id_error()
        if id_error:
            return self._send(404, self.app.page("Not found", "", error=id_error))
        with self.app.lock:
            try:
                self._get()
            except OverflowError:
                # An id beyond sqlite's int64 cannot exist.
                self._send(404, self.app.page("Not found", ""))
            except ConnectionError:
                # Client went away mid-reply; nothing to answer.
                self.close_connection = True
            except Exception as exc:  # keep the screen alive
                reference = secrets.token_hex(4)
                log_unexpected_error(
                    exc,
                    self.command,
                    route_template(unquote(urlparse(self.path).path)),
                    reference,
                )
                self.app.store.rollback_unfinished_transaction()
                self._send(
                    500,
                    self.app.page(
                        "Error",
                        "",
                        error=(f"Something went wrong. Reference: {reference}."),
                    ),
                )

    def do_POST(self) -> None:
        self._started = time.monotonic()
        host_error = self._host_error()
        if host_error:
            return self._refuse(403, host_error)
        length, length_error, length_status = self._content_length()
        if length is None or length_error:
            return self._refuse(
                length_status or 400,
                length_error or "Request refused.",
            )
        # Read the body before taking the lock: a body still
        # arriving must not freeze every other screen while its
        # socket is held open.
        try:
            body = self.rfile.read(length) if length else b""
        except ConnectionError:
            # Client disconnected mid-body; nothing was saved,
            # and there is nobody left to answer.
            self.close_connection = True
            return None
        if len(body) < length:
            # The connection ended before the declared body
            # arrived. Acting on the partial body could save
            # half a submission, so refuse it by name instead;
            # if the client is already gone the refusal send
            # ends quietly.
            return self._refuse(
                400,
                "Request refused. The submission arrived "
                f"incomplete ({len(body)} of {length} bytes), "
                "so nothing was saved. Submit the form again.",
            )
        with self.app.lock:
            content_type = self.headers.get("Content-Type") or ""
            try:
                if content_type.startswith("multipart/form-data"):
                    fields, files, duplicate_files = parse_multipart(body, content_type)
                else:
                    # Blank values are read as typed: dropping
                    # ``name=`` would read a blank confirmation
                    # checkbox as unticked and let a blank-plus-value
                    # repeat slip past the duplicate-field refusal.
                    fields = parse_qs(body.decode("utf-8"), keep_blank_values=True)
                    files, duplicate_files = {}, []
            except Exception as exc:
                return self._send(400, self.app.page("Bad request", "", error=str(exc)))
            security_error = self._check_post_security(fields)
            if security_error:
                return self._send(
                    403,
                    self.app.page("Rejected", "", error=security_error),
                )
            query_error = self._duplicate_query_error()
            if query_error:
                return self._send(
                    400,
                    self.app.page("Bad request", "", error=query_error),
                )
            duplicate_error = self._duplicate_field_error(
                fields, files, duplicate_files
            )
            if duplicate_error:
                return self._send(
                    400,
                    self.app.page("Bad request", "", error=duplicate_error),
                )
            id_error = self._path_id_error()
            if id_error:
                return self._send(404, self.app.page("Not found", "", error=id_error))
            try:
                location = self._post(fields, files)
                if isinstance(location, tuple):
                    return self._send(location[0], location[1])
            except OverflowError:
                # An id beyond sqlite's int64 cannot exist.
                self.app.store.rollback_unfinished_transaction()
                return self._send(404, self.app.page("Not found", ""))
            except (StoreError, ValueError) as exc:
                self.app.store.rollback_unfinished_transaction()
                # An adjudication refusal (e.g. blank reason) keeps
                # the lead on that task's adjudication page, queue
                # intact, even when the request carries no Referer.
                adjudicate = re.fullmatch(
                    r"/item/(\d+)/(?:adjudicate|correct-final"
                    r"(?:/preview)?)",
                    unquote(urlparse(self.path).path),
                )
                deliver = re.fullmatch(
                    r"/batch/(\d+)/deliver",
                    unquote(urlparse(self.path).path),
                )
                assign = re.fullmatch(
                    r"/batch/(\d+)/assign",
                    unquote(urlparse(self.path).path),
                )
                if adjudicate:
                    path = f"/item/{adjudicate.group(1)}"
                elif deliver:
                    # A delivery-blocked refusal keeps the lead on
                    # the delivery page, blocked list in view.
                    path = f"/batch/{deliver.group(1)}/deliver"
                elif assign:
                    # An assignment refusal (e.g. labeler left)
                    # keeps the lead on the batch assignment page.
                    path = f"/batch/{assign.group(1)}"
                else:
                    referer = self.headers.get("Referer") or "/"
                    path = urlparse(referer).path or "/"
                return self._redirect(f"{path}?err={quote(str(exc))}")
            except ConnectionError:
                # Client went away mid-reply; nothing to answer.
                self.app.store.rollback_unfinished_transaction()
                self.close_connection = True
                return None
            except Exception as exc:  # keep the screen alive
                reference = secrets.token_hex(4)
                log_unexpected_error(
                    exc,
                    self.command,
                    route_template(unquote(urlparse(self.path).path)),
                    reference,
                )
                self.app.store.rollback_unfinished_transaction()
                return self._send(
                    500,
                    self.app.page(
                        "Error",
                        "",
                        error=(
                            "Something went wrong. "
                            f"Reference: {reference}; nothing from the "
                            "unfinished transaction was saved"
                        ),
                    ),
                )
            return self._redirect(location)
