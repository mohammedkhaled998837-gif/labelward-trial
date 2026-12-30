"""Reading wage statements: totals, history, accountant CSV."""

import io
from collections.abc import Sequence
from decimal import Decimal, localcontext

from .csv_writer import csv_writer
from .store_admin_types import EventRow, event_row
from .store_common import StoreError
from .store_contract import StoreContract
from .store_wages import (
    WageEntryRow,
    WageHistoryRow,
    WageStatementRow,
    _hours_text,
    _pay,
    exact_difference,
    exact_quantize,
    exact_sum,
)


def median_hourly_rate(rates: Sequence[Decimal]) -> Decimal | None:
    """Median hourly rate of a statement's active entries: each
    active entry carries its recorded rate, weighted equally;
    the middle rate, or the mean of the two middle rates for an
    even entry count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location), exact Decimal at
    any typed length. Cancelled entries stay outside, a labeler
    with no entry is not invented, and with no active entry the
    median is undefined, never 0. No typical rate is imposed."""
    ordered = sorted(rates)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    pair_sum = exact_sum([ordered[middle - 1], ordered[middle]])
    with localcontext() as context:
        context.prec = len(pair_sum.as_tuple().digits) + 2
        return pair_sum / 2


def median_hourly_rate_text(rates: Sequence[Decimal]) -> str:
    median = median_hourly_rate(rates)
    return "undefined" if median is None else format(median, "f")


class StoreWagesReadMixin(StoreContract):
    def list_wage_statement_events(self) -> list[EventRow]:
        """Every wage statement create/cancel/restore decision,
        newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('wage_statement_created', 'wage_statement_cancelled', "
                "'wage_statement_restored') ORDER BY id DESC"
            )
        ]

    def list_wage_entry_events(self) -> list[EventRow]:
        """Every wage entry add/correct/cancel/restore decision,
        newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('wage_entry_added', 'wage_entry_corrected', "
                "'wage_entry_cancelled', 'wage_entry_restored') "
                "ORDER BY id DESC"
            )
        ]

    def get_wage_statement(self, statement_id: int) -> WageStatementRow | None:
        row = self.db.execute(
            "SELECT * FROM wage_statements WHERE id = ?", (statement_id,)
        ).fetchone()
        if row is None:
            return None
        places = int(row["decimal_places"])
        entries: list[WageEntryRow] = []
        cancelled_count = 0
        active_hours: list[Decimal] = []
        active_pays: list[Decimal] = []
        for entry in self.db.execute(
            "SELECT * FROM wage_entries WHERE statement_id = ? "
            "ORDER BY labeler_name, id",
            (statement_id,),
        ):
            pay = _pay(
                Decimal(str(entry["hours"])),
                Decimal(str(entry["hourly_rate"])),
                places,
            )
            if entry["cancelled_at"]:
                cancelled_count += 1
            else:
                active_hours.append(Decimal(str(entry["hours"])))
                active_pays.append(pay)
            entries.append(
                {
                    "id": int(entry["id"]),
                    "statement_id": statement_id,
                    "labeler_id": int(entry["labeler_id"]),
                    "labeler_name": str(entry["labeler_name"]),
                    "hours": str(entry["hours"]),
                    "hourly_rate": str(entry["hourly_rate"]),
                    "pay": format(pay, "f"),
                    "recorded_by": str(entry["recorded_by"]),
                    "created_at": str(entry["created_at"]),
                    "cancelled_at": entry["cancelled_at"],
                    "cancelled_by": entry["cancelled_by"],
                    "cancel_reason": entry["cancel_reason"],
                }
            )
        # Exact copied total from the line amounts as TEXT, never float.
        copied_amounts = [
            Decimal(str(r["amount"]))
            for r in self.db.execute(
                "SELECT l.amount FROM payout_lines l JOIN payout_batches b "
                "ON b.id = l.batch_id WHERE b.statement_id = ? AND b.id = "
                "(SELECT MAX(id) FROM payout_batches WHERE statement_id = ?)",
                (statement_id, statement_id),
            )
        ]
        total_now = exact_quantize(exact_sum(active_pays), places)
        copied_total = (
            exact_quantize(exact_sum(copied_amounts), places)
            if copied_amounts
            else None
        )
        return {
            "id": statement_id,
            "period_start": str(row["period_start"]),
            "period_end": str(row["period_end"]),
            "currency": str(row["currency"]),
            "decimal_places": places,
            "created_by": str(row["created_by"]),
            "created_at": str(row["created_at"]),
            "cancelled_at": row["cancelled_at"],
            "cancelled_by": row["cancelled_by"],
            "cancel_reason": row["cancel_reason"],
            "entries": entries,
            "cancelled_count": cancelled_count,
            "total_hours": _hours_text(exact_sum(active_hours)),
            "total_pay": format(total_now, "f"),
            "copied_total": (
                None if copied_total is None else format(copied_total, "f")
            ),
            "correction_difference": (
                None
                if copied_total is None
                else format(
                    exact_quantize(exact_difference(total_now, copied_total), places),
                    "f",
                )
            ),
        }

    def list_wage_statements(self) -> list[WageStatementRow]:
        ids = [
            int(row["id"])
            for row in self.db.execute(
                "SELECT id FROM wage_statements ORDER BY period_start, id"
            )
        ]
        statements = [self.get_wage_statement(i) for i in ids]
        return [s for s in statements if s is not None]

    def wage_statement_missing_labelers(self, statement_id: int) -> list[str]:
        """Registered labelers with no entry row in this statement.

        They are not in the total; naming them on the screen, the
        print view, and the CSV keeps the total from excluding
        anyone silently. A cancelled entry is already named on
        its own row, so only labelers with no row at all appear.
        A labeler who joined after the period stays named with
        "joined <date>, after this period": registering the team
        today must not make anyone vanish from last week's
        statement without a word. Only a labeler whose left
        date is before the period is not named; one who left
        mid-period still is.
        """
        names = []
        for row in self.db.execute(
            "SELECT name, joined_date, "
            "(SELECT period_end FROM wage_statements WHERE id = ?) "
            "AS period_end FROM labelers WHERE id NOT IN "
            "(SELECT labeler_id FROM wage_entries "
            "WHERE statement_id = ?) "
            "AND (left_date IS NULL OR left_date >= "
            "(SELECT period_start FROM wage_statements WHERE id = ?)) "
            "ORDER BY name",
            (statement_id, statement_id, statement_id),
        ):
            joined = row["joined_date"]
            if joined is not None and str(joined) > str(row["period_end"]):
                names.append(f"{row['name']} (joined {joined}, after this period)")
            else:
                names.append(str(row["name"]))
        return names

    def wage_entry_history(self, entry_id: int) -> list[WageHistoryRow]:
        return [
            {
                "id": int(row["id"]),
                "entry_id": entry_id,
                "old_hours": str(row["old_hours"]),
                "new_hours": str(row["new_hours"]),
                "old_hourly_rate": str(row["old_hourly_rate"]),
                "new_hourly_rate": str(row["new_hourly_rate"]),
                "reason": str(row["reason"]),
                "actor": str(row["actor"]),
                "created_at": str(row["created_at"]),
            }
            for row in self.db.execute(
                "SELECT * FROM wage_entry_history WHERE entry_id = ? ORDER BY id",
                (entry_id,),
            )
        ]

    def wage_statement_csv(self, statement_id: int) -> bytes:
        """The accountant statement: period, currency, one row per
        active entry, and the total the lines add to."""
        statement = self.get_wage_statement(statement_id)
        if statement is None:
            raise StoreError(f"statement {statement_id} does not exist")
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement_id} is cancelled "
                f"({statement['cancel_reason']}); restore it before "
                "exporting"
            )

        def cell(text: str) -> str:
            # A name or currency starting with a formula sign must not
            # become a spreadsheet formula in the accountant's file.
            return "'" + text if text[:1] in ("=", "+", "-", "@") else text

        median = median_hourly_rate(
            [
                Decimal(entry["hourly_rate"])
                for entry in statement["entries"]
                if not entry["cancelled_at"]
            ]
        )
        median_text = "" if median is None else format(median, "f")
        out = io.StringIO()
        writer = csv_writer(out, lineterminator="\n")
        writer.writerow(["Period", statement["period_start"], statement["period_end"]])
        writer.writerow(["Currency", cell(statement["currency"])])
        writer.writerow(["Decimal places", statement["decimal_places"]])
        writer.writerow(
            ["Labeler", "Hours", "Hourly rate", "Currency", "Pay", "median_hourly_rate"]
        )
        for entry in statement["entries"]:
            if entry["cancelled_at"]:
                continue
            writer.writerow(
                [
                    cell(entry["labeler_name"]),
                    entry["hours"],
                    entry["hourly_rate"],
                    cell(statement["currency"]),
                    entry["pay"],
                    median_text,
                ]
            )
        writer.writerow(
            [
                "Total",
                statement["total_hours"],
                "",
                cell(statement["currency"]),
                statement["total_pay"],
                median_text,
            ]
        )
        if statement["cancelled_count"]:
            writer.writerow(
                ["Cancelled entries excluded", statement["cancelled_count"]]
            )
            # Name each excluded entry with its reason, so an unpaid
            # labeler is never an anonymous count in the export.
            for entry in statement["entries"]:
                if entry["cancelled_at"]:
                    writer.writerow(
                        [
                            "Cancelled entry excluded",
                            cell(entry["labeler_name"]),
                            cell(entry["cancel_reason"] or ""),
                        ]
                    )
        if statement["copied_total"] is not None:
            writer.writerow(
                ["Copied into payout batch total", statement["copied_total"]]
            )
            writer.writerow(
                [
                    "Correction difference since copy",
                    statement["correction_difference"],
                ]
            )
        for name in self.wage_statement_missing_labelers(statement_id):
            writer.writerow(["No entry in this statement", cell(name)])
        return out.getvalue().encode("utf-8")
