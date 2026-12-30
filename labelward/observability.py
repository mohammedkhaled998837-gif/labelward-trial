"""Structured JSON logs and Prometheus metrics for the operator.

One JSON line per request (method, route template, status, duration)
and a ``/metrics`` endpoint in Prometheus text format. Query strings,
form contents, file contents, and record names are never logged or
used as metric labels: the route is a template such as
``/batch/{id}/quality``, and an unrecognized path is ``/other``.
"""

import re
import sys
import time
from typing import TextIO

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
    # POST actions under a batch/item keep their action name, which is
    # one of the program's own words; anything else is not echoed.
    match = re.fullmatch(r"/(batch|item)/\d+/([a-z][a-z-]*)", path)
    if match:
        return f"/{match.group(1)}/{{id}}/{match.group(2)}"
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


def ensure_logging() -> None:
    """Configure JSON logging once, unless a caller already did."""
    if not _configured:
        configure_logging()
