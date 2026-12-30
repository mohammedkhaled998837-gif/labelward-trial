"""Hours and pay per labeler: the accountant statement.

The leader declares everything money-shaped: the pay period, the
currency name, the decimal places, each labeler's hours, and the
hourly rate. Nothing is preselected or defaulted, and a blank is
refused by name instead of filled in. Money is Decimal end to end
(stored as TEXT, never float): pay per line is hours x rate rounded
half-up to the statement's declared places, and the statement total
is the sum of the rounded lines, so the accountant's lines add to
the total exactly.
"""

import re
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import TypedDict

from .store_common import (
    StoreError,
    canonical_name,
    check_name_length,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract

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


def _hours_text(hours: Decimal) -> str:
    # Trim trailing zeros by hand: Decimal.normalize() rounds to
    # the ambient context precision and would silently change
    # long typed hours.
    text = format(hours, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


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


class StoreWagesMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    # ------------------------------------------------------------ create

    def create_wage_statement(
        self,
        period_start: str,
        period_end: str,
        currency: str,
        decimal_places: str,
        *,
        created_by: str,
    ) -> int:
        start = recorded_date(period_start, "period start")
        end = recorded_date(period_end, "period end")
        if start is None:
            raise StoreError("period start is required; nothing was saved")
        if end is None:
            raise StoreError("period end is required; nothing was saved")
        if end < start:
            raise StoreError(
                f"period end {end} is before period start {start}; nothing was saved"
            )
        currency = canonical_name(currency or "")
        if not currency:
            raise StoreError(
                "currency is required: name the currency the leader "
                "pays in; nothing was saved"
            )
        check_name_length(currency, "currency")
        places_text = (decimal_places or "").strip(" \t").translate(_ARABIC_INDIC)
        if not places_text:
            raise StoreError(
                "decimal places is required: declare how many places "
                "pay is rounded to; nothing was saved"
            )
        if (
            not re.fullmatch(r"[0-9]+", places_text)
            or len(places_text.lstrip("0")) > 2
            or int(places_text) > 10
        ):
            raise StoreError(
                "decimal places must be a whole number from 0 to 10, "
                f"got {decimal_places!r}; nothing was saved"
            )
        actor = _actor(created_by, "who created the statement")
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO wage_statements (period_start, period_end, "
                "currency, decimal_places, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (start, end, currency, int(places_text), actor, now_iso()),
            )
            statement_id = int(cursor.lastrowid or 0)
            self._event(
                None,
                None,
                "wage_statement_created",
                actor,
                f"statement {statement_id} {start}..{end} {currency}",
            )
        return statement_id

    def add_wage_entry(
        self,
        statement_id: int,
        labeler_id: int,
        hours: str,
        hourly_rate: str,
        *,
        recorded_by: str,
    ) -> int:
        statement = self._wage_statement_row(statement_id)
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement_id} is cancelled; restore it "
                "before adding entries; nothing was saved"
            )
        labeler = self.db.execute(
            "SELECT name FROM labelers WHERE id = ?", (labeler_id,)
        ).fetchone()
        if labeler is None:
            raise StoreError(f"labeler {labeler_id} does not exist; nothing was saved")
        hours_dec = _decimal(hours, "hours")
        if hours_dec <= 0:
            raise StoreError(
                f"hours must be more than zero, got {hours!r}; nothing was saved"
            )
        rate_dec = _decimal(hourly_rate, "hourly rate")
        actor = _actor(recorded_by, "who recorded the hours")
        existing = self.db.execute(
            "SELECT id FROM wage_entries WHERE statement_id = ? "
            "AND labeler_id = ? AND cancelled_at IS NULL",
            (statement_id, labeler_id),
        ).fetchone()
        if existing is not None:
            raise StoreError(
                f"{labeler['name']} already has an entry in statement "
                f"{statement_id}; correct that entry instead of adding "
                "a second one; nothing was saved"
            )
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO wage_entries (statement_id, labeler_id, "
                "labeler_name, hours, hourly_rate, recorded_by, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    statement_id,
                    labeler_id,
                    str(labeler["name"]),
                    _hours_text(hours_dec),
                    format(rate_dec, "f"),
                    actor,
                    now_iso(),
                ),
            )
            entry_id = int(cursor.lastrowid or 0)
            self._event(
                None,
                None,
                "wage_entry_added",
                actor,
                f"statement {statement_id} {labeler['name']} "
                f"{_hours_text(hours_dec)} h",
            )
        return entry_id

    # ------------------------------------------------------- correct/undo

    def _wage_statement_active(self, statement_id: int) -> None:
        statement = self._wage_statement_row(statement_id)
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement_id} is cancelled; restore it "
                "before changing entries; nothing was saved"
            )

    def correct_wage_entry(
        self,
        statement_id: int,
        entry_id: int,
        hours: str,
        hourly_rate: str,
        *,
        reason: str,
        actor: str,
    ) -> None:
        self._wage_statement_active(statement_id)
        entry = self._wage_entry_row(statement_id, entry_id)
        if entry["cancelled_at"]:
            raise StoreError(
                "this entry is cancelled; restore it before correcting; "
                "nothing was saved"
            )
        hours_dec = _decimal(hours, "hours")
        if hours_dec <= 0:
            raise StoreError(
                f"hours must be more than zero, got {hours!r}; nothing was saved"
            )
        rate_dec = _decimal(hourly_rate, "hourly rate")
        reason = (reason or "").strip()
        if not reason:
            raise StoreError(
                "a reason is required to correct hours or rate; nothing was saved"
            )
        who = _actor(actor, "who corrected the entry")
        with self.db:
            self.db.execute(
                "INSERT INTO wage_entry_history (entry_id, old_hours, "
                "new_hours, old_hourly_rate, new_hourly_rate, reason, "
                "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry_id,
                    entry["hours"],
                    _hours_text(hours_dec),
                    entry["hourly_rate"],
                    format(rate_dec, "f"),
                    reason,
                    who,
                    now_iso(),
                ),
            )
            self.db.execute(
                "UPDATE wage_entries SET hours = ?, hourly_rate = ? WHERE id = ?",
                (_hours_text(hours_dec), format(rate_dec, "f"), entry_id),
            )
            self._event(
                None,
                None,
                "wage_entry_corrected",
                who,
                f"statement {statement_id} {entry['labeler_name']}: {reason}",
            )

    def cancel_wage_entry(
        self, statement_id: int, entry_id: int, *, reason: str, actor: str
    ) -> None:
        self._wage_statement_active(statement_id)
        entry = self._wage_entry_row(statement_id, entry_id)
        if entry["cancelled_at"]:
            raise StoreError("this entry is already cancelled")
        reason = (reason or "").strip()
        if not reason:
            raise StoreError(
                "a reason is required to cancel an entry; nothing was saved"
            )
        who = _actor(actor, "who cancelled the entry")
        with self.db:
            self.db.execute(
                "UPDATE wage_entries SET cancelled_at = ?, "
                "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
                (now_iso(), who, reason, entry_id),
            )
            self._event(
                None,
                None,
                "wage_entry_cancelled",
                who,
                f"statement {statement_id} {entry['labeler_name']}: {reason}",
            )

    def restore_wage_entry(
        self, statement_id: int, entry_id: int, *, reason: str, actor: str
    ) -> None:
        self._wage_statement_active(statement_id)
        entry = self._wage_entry_row(statement_id, entry_id)
        if not entry["cancelled_at"]:
            raise StoreError("this entry is not cancelled")
        reason = (reason or "").strip()
        if not reason:
            raise StoreError(
                "a reason is required to restore an entry; nothing was saved"
            )
        who = _actor(actor, "who restored the entry")
        clash = self.db.execute(
            "SELECT id FROM wage_entries WHERE statement_id = ? "
            "AND labeler_id = ? AND cancelled_at IS NULL AND id != ?",
            (statement_id, entry["labeler_id"], entry_id),
        ).fetchone()
        if clash is not None:
            raise StoreError(
                f"{entry['labeler_name']} already has an active entry "
                f"in statement {statement_id}; cancel that one first; "
                "nothing was saved"
            )
        with self.db:
            self.db.execute(
                "UPDATE wage_entries SET cancelled_at = NULL, "
                "cancelled_by = NULL, cancel_reason = NULL WHERE id = ?",
                (entry_id,),
            )
            self._event(
                None,
                None,
                "wage_entry_restored",
                who,
                f"statement {statement_id} {entry['labeler_name']}: {reason}",
            )

    def cancel_wage_statement(
        self, statement_id: int, *, reason: str, actor: str
    ) -> None:
        statement = self._wage_statement_row(statement_id)
        if statement["cancelled_at"]:
            raise StoreError(f"statement {statement_id} is already cancelled")
        reason = (reason or "").strip()
        if not reason:
            raise StoreError(
                "a reason is required to cancel a statement; nothing was saved"
            )
        who = _actor(actor, "who cancelled the statement")
        with self.db:
            self.db.execute(
                "UPDATE wage_statements SET cancelled_at = ?, "
                "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
                (now_iso(), who, reason, statement_id),
            )
            self._event(
                None,
                None,
                "wage_statement_cancelled",
                who,
                f"statement {statement_id}: {reason}",
            )

    def restore_wage_statement(
        self, statement_id: int, *, reason: str, actor: str
    ) -> None:
        statement = self._wage_statement_row(statement_id)
        if not statement["cancelled_at"]:
            raise StoreError(f"statement {statement_id} is not cancelled")
        reason = (reason or "").strip()
        if not reason:
            raise StoreError(
                "a reason is required to restore a statement; nothing was saved"
            )
        who = _actor(actor, "who restored the statement")
        with self.db:
            self.db.execute(
                "UPDATE wage_statements SET cancelled_at = NULL, "
                "cancelled_by = NULL, cancel_reason = NULL WHERE id = ?",
                (statement_id,),
            )
            self._event(
                None,
                None,
                "wage_statement_restored",
                who,
                f"statement {statement_id}: {reason}",
            )

    # -------------------------------------------------------------- read

    def _wage_statement_row(self, statement_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM wage_statements WHERE id = ?", (statement_id,)
        ).fetchone()
        if row is None:
            raise StoreError(f"statement {statement_id} does not exist")
        return row

    def _wage_entry_row(self, statement_id: int, entry_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM wage_entries WHERE id = ? AND statement_id = ?",
            (entry_id, statement_id),
        ).fetchone()
        if row is None:
            raise StoreError(f"entry {entry_id} is not in statement {statement_id}")
        return row
