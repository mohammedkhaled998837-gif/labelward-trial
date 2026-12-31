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
from decimal import Decimal

from .store_common import (
    StoreError,
    atomic_press,
    canonical_name,
    check_name_length,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_wages_money import (
    _ARABIC_INDIC,
    _PLAIN_DECIMAL,
    WageEntryRow,
    WageHistoryRow,
    WageStatementRow,
    _actor,
    _decimal,
    _exact_context,
    _hours_text,
    _pay,
    exact_difference,
    exact_percent,
    exact_quantize,
    exact_sum,
)

__all__ = [
    "StoreWagesMixin",
    "WageEntryRow",
    "WageHistoryRow",
    "WageStatementRow",
    "_ARABIC_INDIC",
    "_PLAIN_DECIMAL",
    "_actor",
    "_decimal",
    "_exact_context",
    "_hours_text",
    "_pay",
    "exact_difference",
    "exact_percent",
    "exact_quantize",
    "exact_sum",
]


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
        # Leading zeros are the same number typed plainly; strip
        # them before int() so a long run of zeros cannot crash
        # the press on Python's integer string conversion limit.
        places_digits = places_text.lstrip("0")
        if (
            not re.fullmatch(r"[0-9]+", places_text)
            or len(places_digits) > 2
            or int(places_digits or "0") > 10
        ):
            raise StoreError(
                "decimal places must be a whole number from 0 to 10, "
                f"got {decimal_places!r}; nothing was saved"
            )
        actor = _actor(created_by, "who created the statement")
        with self.atomic("saving the wage change"):
            cursor = self.db.execute(
                "INSERT INTO wage_statements (period_start, period_end, "
                "currency, decimal_places, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (start, end, currency, int(places_digits or "0"), actor, now_iso()),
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

    def _refuse_wage_outside_employment(
        self, statement: sqlite3.Row, labeler_id: int
    ) -> None:
        """Hours for a period entirely before joining or after
        leaving cannot have been worked; a period she was there
        for part of still records, as the missing-labelers list
        already reads it."""
        labeler = self.db.execute(
            "SELECT name, joined_date, left_date, left_reason "
            "FROM labelers WHERE id = ?",
            (labeler_id,),
        ).fetchone()
        if labeler is None:
            return
        if labeler["left_date"] and labeler["left_date"] < statement["period_start"]:
            raise StoreError(
                f"{labeler['name']} left the team "
                f"({labeler['left_date']}: {labeler['left_reason']}) "
                f"before this statement period "
                f"{statement['period_start']}..{statement['period_end']} "
                "began, so no hours in it can be hers; "
                "nothing was saved"
            )
        if labeler["joined_date"] and labeler["joined_date"] > statement["period_end"]:
            raise StoreError(
                f"{labeler['name']} joined {labeler['joined_date']}, "
                f"after this statement period "
                f"{statement['period_start']}..{statement['period_end']} "
                "ended, so no hours in it can be hers; "
                "nothing was saved"
            )

    @atomic_press("adding the wage entry")
    def add_wage_entry(
        self,
        statement_id: int,
        labeler_id: int,
        hours: str,
        hourly_rate: str,
        *,
        recorded_by: str,
        confirm_duplicate_period: bool = False,
        duplicate_period_reason: str = "",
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
        self._refuse_wage_outside_employment(statement, labeler_id)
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
        duplicate = self.db.execute(
            "SELECT s.id AS statement_id, e.hours FROM wage_entries e "
            "JOIN wage_statements s ON s.id = e.statement_id "
            "WHERE e.labeler_id = ? AND e.statement_id <> ? "
            "AND e.cancelled_at IS NULL AND s.cancelled_at IS NULL "
            "AND s.period_start <= ? AND s.period_end >= ? "
            "ORDER BY s.id LIMIT 1",
            (
                labeler_id,
                statement_id,
                statement["period_end"],
                statement["period_start"],
            ),
        ).fetchone()
        duplicate_reason = (duplicate_period_reason or "").strip()
        if duplicate is not None and not (
            confirm_duplicate_period and duplicate_reason
        ):
            raise StoreError(
                f"{labeler['name']} already has {duplicate['hours']} h "
                f"in statement {duplicate['statement_id']} for an "
                "overlapping period; tick the confirmation mark and "
                "write why this second statement is right, then add "
                "the entry again; nothing was saved"
            )
        with self.atomic("saving the wage change"):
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
                f"{_hours_text(hours_dec)} h"
                + (
                    f"; second statement for the period confirmed: {duplicate_reason}"
                    if duplicate is not None
                    else ""
                ),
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

    @atomic_press("correcting the wage entry")
    def correct_wage_entry(
        self,
        statement_id: int,
        entry_id: int,
        hours: str,
        hourly_rate: str,
        *,
        reason: str,
        actor: str,
        expected_hours: str | None = None,
        expected_hourly_rate: str | None = None,
    ) -> None:
        self._wage_statement_active(statement_id)
        entry = self._wage_entry_row(statement_id, entry_id)
        if expected_hours is not None or expected_hourly_rate is not None:
            seen_hours = _decimal(expected_hours or "", "hours on the screen")
            seen_rate = _decimal(
                expected_hourly_rate or "", "hourly rate on the screen"
            )
            if seen_hours != Decimal(str(entry["hours"])) or seen_rate != Decimal(
                str(entry["hourly_rate"])
            ):
                raise StoreError(
                    f"this entry changed since the screen was opened: "
                    f"it now reads {entry['hours']} h x "
                    f"{entry['hourly_rate']}, not {expected_hours} h x "
                    f"{expected_hourly_rate}; reload the statement and "
                    "correct from what it shows now; nothing was saved"
                )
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
        with self.atomic("saving the wage change"):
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

    @atomic_press("cancelling the wage entry")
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
        with self.atomic("saving the wage change"):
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

    @atomic_press("restoring the wage entry")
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
        self._refuse_wage_outside_employment(
            self._wage_statement_row(statement_id), int(entry["labeler_id"])
        )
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
        with self.atomic("saving the wage change"):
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

    @atomic_press("cancelling the wage statement")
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
        with self.atomic("saving the wage change"):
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

    @atomic_press("restoring the wage statement")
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
        with self.atomic("saving the wage change"):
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
