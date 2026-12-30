"""Wage row shapes and exact money helpers for wage statements.

Split out of store_wages.py move-only: the row types, the plain
decimal reader, and the exact Decimal arithmetic the statement
writer and readers share. store_wages re-exports every name here
so existing imports keep working unchanged.
"""

import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import TypedDict

from .store_common import StoreError, canonical_name, check_name_length

_ARABIC_INDIC = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789"
)
_PLAIN_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?")


class WageEntryRow(TypedDict):
    """One wage entry with its computed pay, as the screen shows it."""

    id: int
    statement_id: int
    labeler_id: int
    labeler_name: str
    hours: str
    hourly_rate: str
    pay: str
    recorded_by: str
    created_at: str
    cancelled_at: str | None
    cancelled_by: str | None
    cancel_reason: str | None


class WageStatementRow(TypedDict):
    """One pay statement with its active entries and totals."""

    id: int
    period_start: str
    period_end: str
    currency: str
    decimal_places: int
    created_by: str
    created_at: str
    cancelled_at: str | None
    cancelled_by: str | None
    cancel_reason: str | None
    entries: list[WageEntryRow]
    cancelled_count: int
    total_hours: str
    total_pay: str
    copied_total: str | None
    correction_difference: str | None


class WageHistoryRow(TypedDict):
    """One correction of an entry's hours/rate, old and new kept."""

    id: int
    entry_id: int
    old_hours: str
    new_hours: str
    old_hourly_rate: str
    new_hourly_rate: str
    reason: str
    actor: str
    created_at: str


def _decimal(value: str, what: str) -> Decimal:
    """Read a plain decimal as typed; refuse spellings nobody typed
    as money (exponents, underscores, signs) naming the value."""
    text = (value or "").strip(" \t").translate(_ARABIC_INDIC)
    if not text:
        raise StoreError(f"{what} is required; nothing was saved")
    if not _PLAIN_DECIMAL.fullmatch(text):
        raise StoreError(
            f"{what} must be a plain number like 37.5, got {value!r}; nothing was saved"
        )
    return Decimal(text)


def exact_decimal_text(value: Decimal) -> str:
    """A typed Decimal exactly as typed, trailing zeros trimmed.

    Trim by hand: Decimal.normalize() rounds to the ambient
    context precision and would silently change long typed
    values, and a fixed-places format rounds them too.
    """
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _hours_text(hours: Decimal) -> str:
    return exact_decimal_text(hours)


@contextmanager
def _exact_context(*values: Decimal, places: int = 0) -> Iterator[None]:
    """Arithmetic context sized from the operands themselves.

    The default Decimal context holds 28 significant digits:
    longer typed hours/rates would round silently in sums or
    raise InvalidOperation in quantize, crashing the statement
    page. No length limit is invented; the context grows with
    what was typed so money stays exact digit for digit.
    """
    prec = 28
    for value in values:
        parts = value.as_tuple()
        exponent = parts.exponent if isinstance(parts.exponent, int) else 0
        prec += len(parts.digits) + abs(exponent)
    with localcontext() as ctx:
        ctx.prec = prec + places + 10
        yield


def exact_quantize(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    with _exact_context(value, places=places):
        return value.quantize(quantum, rounding=ROUND_HALF_UP)


def exact_sum(values: Iterable[Decimal]) -> Decimal:
    items = list(values)
    with _exact_context(*items):
        return sum(items, Decimal(0))


def exact_difference(value: Decimal, subtracted: Decimal) -> Decimal:
    """value - subtracted exact: negating a long Decimal first
    would round it under the default context before any sum."""
    with _exact_context(value, subtracted):
        return value - subtracted


def exact_percent(part: Decimal, whole: Decimal) -> Decimal:
    """part as a percent of whole, half-up to 2 places, exact
    for operands of any typed length."""
    with _exact_context(part, whole, places=2):
        return (part * 100 / whole).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _pay(hours: Decimal, rate: Decimal, places: int) -> Decimal:
    with _exact_context(hours, rate, places=places):
        product = hours * rate
    return exact_quantize(product, places)


def _actor(value: str, what: str) -> str:
    actor = canonical_name(value or "")
    if not actor:
        raise StoreError(f"{what} is required; nothing was saved")
    check_name_length(actor, what)
    return actor
