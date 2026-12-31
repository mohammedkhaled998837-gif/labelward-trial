"""Structured JSON logs and Prometheus metrics for the operator.

One JSON line per request (method, route template, status, duration)
and a ``/metrics`` endpoint in Prometheus text format. Query strings,
form contents, file contents, and record names are never logged or
used as metric labels: the route is a template such as
``/batch/{id}/quality``, and an unrecognized path is ``/other``.
"""

import json
import os
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import TextIO
from urllib.parse import urlparse

import structlog
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

log = structlog.get_logger("labelward")
_configured = False

_STATIC_ROUTES = frozenset(
    {
        "/",
        "/backup",
        "/errors",
        "/health",
        "/import",
        "/instructions",
        "/labelers",
        "/metrics",
        "/month",
        "/month/report.json",
        "/month/report.md",
        "/periods",
        "/projects",
        "/training",
    }
)
_ID_ROUTES = (
    (re.compile(r"^/assignment/\d+$"), "/assignment/{id}"),
    (re.compile(r"^/batch/\d+$"), "/batch/{id}"),
    (
        re.compile(r"^/batch/\d+/(?:items|disagreements|quality|deliver)$"),
        "/batch/{id}/{section}",
    ),
    (re.compile(r"^/delivery/\d+/download$"), "/delivery/{id}/download"),
    (re.compile(r"^/import-report/\d+$"), "/import-report/{id}"),
    (re.compile(r"^/item/\d+$"), "/item/{id}"),
    (re.compile(r"^/labeler/\d+$"), "/labeler/{id}"),
    (re.compile(r"^/period-report/\d+\.(?:md|json)$"), "/period-report/{id}"),
    (re.compile(r"^/training/\d+$"), "/training/{id}"),
)


def _stderr_logger_factory(*_args: object) -> structlog.PrintLogger:
    # Look sys.stderr up per request so redirection still works.
    return structlog.PrintLogger(file=sys.stderr)


def configure_logging(stream: TextIO | None = None) -> None:
    """Send structured JSON log lines to stderr (or ``stream``)."""
    global _configured
    _configured = True
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=(
            structlog.PrintLoggerFactory(file=stream)
            if stream is not None
            else _stderr_logger_factory
        ),
        cache_logger_on_first_use=False,
    )


def route_template(path: str) -> str:
    """The route a path belongs to, with ids and free text removed."""
    if path in _STATIC_ROUTES:
        return path
    for pattern, template in _ID_ROUTES:
        if pattern.fullmatch(path):
            return template
    # An action-shaped word under a batch/item is still typed by the
    # caller, so it is never echoed: a made-up action could carry a
    # person's name into the log and create a new metrics label.
    match = re.fullmatch(r"/(batch|item)/\d+/[a-z][a-z-]*", path)
    if match:
        return f"/{match.group(1)}/{{id}}/{{action}}"
    return "/other"


class Metrics:
    """Per-server Prometheus registry: request count and duration."""

    content_type = CONTENT_TYPE_LATEST

    def __init__(self) -> None:
        self._registry = CollectorRegistry()
        self._requests = Counter(
            "labelward_http_requests_total",
            "HTTP requests answered, by method, route template, and status.",
            labelnames=("method", "route", "status"),
            registry=self._registry,
        )
        self._duration = Histogram(
            "labelward_http_request_duration_seconds",
            "HTTP request duration in seconds, by method and route template.",
            labelnames=("method", "route"),
            registry=self._registry,
        )

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        self._requests.labels(method=method, route=route, status=str(status)).inc()
        self._duration.labels(method=method, route=route).observe(seconds)

    def render(self) -> bytes:
        return generate_latest(self._registry)


def log_request(method: str, route: str, status: int, started: float) -> float:
    """Log one answered request; returns its duration in seconds."""
    seconds = max(time.monotonic() - started, 0.0)
    log.info(
        "request",
        method=method,
        route=route,
        status=status,
        duration_ms=round(seconds * 1000, 3),
    )
    return seconds


ERROR_TRACKING_ENV = "LABELWARD_ERROR_TRACKING_URL"


def _error_place(exc: BaseException) -> str:
    """Where the error was raised: file, line, and function.

    The file is named without its directory, so a log line never
    carries the operator's home path.
    """
    traceback = exc.__traceback__
    if traceback is None:
        return "unknown"
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    frame = traceback.tb_frame
    return (
        f"{Path(frame.f_code.co_filename).name}:{traceback.tb_lineno}"
        f" in {frame.f_code.co_name}"
    )


def _send_tracking(url: str, payload: dict[str, str]) -> None:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            response.read()
    except Exception as exc:  # tracking must never break the screen
        log.warning("error_tracking_failed", error_type=type(exc).__name__)


def log_unexpected_error(
    exc: BaseException, method: str, route: str, reference: str = ""
) -> None:
    """Log an unexpected error with its place and cause.

    The local log line carries the cause as raised, for the operator
    who runs the program. Optional error tracking is off unless
    ``LABELWARD_ERROR_TRACKING_URL`` names an http(s) endpoint; what
    it sends is only the error type, place, method, and route
    template — never the message, which can carry a person's name,
    and never a query string or form contents. Sending runs aside
    so a slow endpoint cannot hold a screen up.
    """
    place = _error_place(exc)
    error_type = type(exc).__name__
    log.error(
        "unexpected_error",
        method=method,
        route=route,
        error_type=error_type,
        error=str(exc),
        place=place,
        reference=reference,
    )
    url = os.environ.get(ERROR_TRACKING_ENV, "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return
    payload = {
        "event": "unexpected_error",
        "error_type": error_type,
        "place": place,
        "method": method,
        "route": route,
    }
    threading.Thread(target=_send_tracking, args=(url, payload), daemon=True).start()


def ensure_logging() -> None:
    """Configure JSON logging once, unless a caller already did."""
    if not _configured:
        configure_logging()
