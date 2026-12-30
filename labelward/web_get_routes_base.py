"""Shared GET route plumbing: one send shape per reply kind.

Each helper sends exactly what the route blocks sent inline and
returns True, so a route family method returns True when it handled
the path and False when the next family should try.
"""

from collections.abc import Mapping

from .web_get_types import _GetApp
from .web_http import HandlerHttpMixin


class _WebGetRouteMixin(HandlerHttpMixin):
    # Set by make_handler/BaseHTTPRequestHandler in web.py; declared
    # here so the mixin's own contract is checked instead of assumed.
    app: _GetApp

    def _web_get_send(
        self,
        status: int,
        body: str | bytes,
        content_type: str = "text/html; charset=utf-8",
        headers: Mapping[str, str] | None = None,
    ) -> bool:
        self._send(status, body, content_type, headers)
        return True

    def _web_get_send_csv(self, content: str | bytes, content_disposition: str) -> bool:
        return self._web_get_send(
            200,
            content,
            "text/csv; charset=utf-8",
            {"Content-Disposition": content_disposition},
        )

    def _web_get_send_or_not_found(self, body: str | bytes | None) -> bool:
        return self._web_get_send(
            200 if body else 404, body or self.app.page("Not found", "")
        )

    def _web_get_send_not_found(self) -> bool:
        return self._web_get_send(404, self.app.page("Not found", ""))

    def _web_get_send_refused(self, text: str) -> bool:
        return self._web_get_send(400, text, "text/plain; charset=utf-8")
