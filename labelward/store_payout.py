"""Wage payout batch from an hours statement, paid tracking.

The leader turns one wage statement into a payout batch: the active
entry amounts are copied (snapshotted) into payout lines, so a later
correction to the statement never moves money already being paid.
The batch reference and the payment method are the leader's own
words; nothing is preselected and no payment date is invented. Each
line is pending until the leader marks it paid with the paid date,
who paid it, and the payment reference; a paid line can be marked
pending again with a reason. One standing batch per statement, so
nobody is paid twice by accident; cancelling a batch with any paid
line is refused naming each paid labeler and payment reference, and
a cancelled batch that already has paid lines (an old database)
blocks a new one by name, so cancel-and-recreate cannot pay anyone
twice either. A cancelled or empty statement is refused by name.
Totals and the paid percent are Decimal over the snapshot lines;
a zero-total batch shows the percent undefined. Beside them stands
the median line amount: the middle snapshot line amount (the mean
of the two middle amounts for an even count, exact Decimal),
after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Paid and pending lines both stand in it,
because both are money this batch owes; a batch with no lines has
no median, undefined and never 0, and no typical-line target is
invented.
"""

import csv
import io
import sqlite3
from decimal import Decimal, localcontext
from typing import TypedDict, cast

from .store_common import (
    StoreError,
    _csv_cell,
    now_iso,
    recorded_date,
)
from .store_common import required_name as _required
from .store_contract import StoreContract
from .store_wages import (
    _pay,
    exact_difference,
    exact_percent,
    exact_quantize,
    exact_sum,
)


class PayoutLineRow(TypedDict):
    id: int
    labeler_name: str
    amount: str
    status: str
    paid_on: str | None
    paid_by: str | None
    payment_reference: str | None
    pending_reason: str | None


class PayoutBatchRow(TypedDict):
    id: int
    statement_id: int
    reference: str
    method: str
    currency: str
    decimal_places: int
    created_by: str
    created_at: str
    cancelled_at: str | None
    cancelled_by: str | None
    cancel_reason: str | None
    lines: list[PayoutLineRow]
    total: str
    paid_total: str
    remaining: str
    paid_percent: str | None
    median_line_amount: str | None


def _median_line_amount(amounts: list[Decimal], places: int) -> str | None:
    """Middle snapshot line amount (mean of the two middle amounts
    for an even count), exact Decimal, after the NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location. No lines means no median, never 0."""
    if not amounts:
        return None
    ordered = sorted(amounts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return format(exact_quantize(ordered[middle], places), "f")
    pair_sum = exact_sum([ordered[middle - 1], ordered[middle]])
    with localcontext() as context:
        context.prec = len(pair_sum.as_tuple().digits) + 2
        return format(pair_sum / 2, "f")


class StorePayoutMixin(StoreContract):
    def create_payout_batch(
        self, statement_id: int, reference: str, method: str, created_by: str
    ) -> int:
        ref = _required(reference, "the payout batch reference")
        how = _required(method, "the payment method")
        who = _required(created_by, "who created the payout batch")
        statement = self.db.execute(
            "SELECT * FROM wage_statements WHERE id = ?", (statement_id,)
        ).fetchone()
        if statement is None:
            raise StoreError(
                f"statement {statement_id} does not exist; nothing was saved"
            )
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement_id} is cancelled "
                f"({statement['cancel_reason']}); restore it before "
                "creating a payout batch; nothing was saved"
            )
        standing = self.db.execute(
            "SELECT id, reference FROM payout_batches "
            "WHERE statement_id = ? AND cancelled_at IS NULL",
            (statement_id,),
        ).fetchone()
        if standing is not None:
            raise StoreError(
                f"statement {statement_id} already has a standing payout "
                f"batch ({standing['reference']!r}); cancel it before "
                "creating another, so nobody is paid twice; "
                "nothing was saved"
            )
        paid_in_cancelled = list(
            self.db.execute(
                "SELECT b.reference AS batch_reference, l.labeler_name, "
                "l.amount, l.payment_reference FROM payout_lines l "
                "JOIN payout_batches b ON b.id = l.batch_id "
                "WHERE b.statement_id = ? AND b.cancelled_at IS NOT NULL "
                "AND l.status = 'paid' ORDER BY b.id, l.labeler_name, l.id",
                (statement_id,),
            )
        )
        if paid_in_cancelled:
            named = "; ".join(
                f"{row['labeler_name']} was already paid {row['amount']} "
                f"({row['payment_reference']}) in cancelled batch "
                f"{row['batch_reference']!r}"
                for row in paid_in_cancelled
            )
            raise StoreError(
                f"statement {statement_id} cannot get a new payout batch: "
                f"{named}; restore that batch instead, or restore it, mark "
                "the line pending with a reason if the money came back, "
                "and cancel it again, so "
                "nobody is paid twice; nothing was saved"
            )
        places = int(statement["decimal_places"])
        entries = list(
            self.db.execute(
                "SELECT labeler_name, hours, hourly_rate FROM wage_entries "
                "WHERE statement_id = ? AND cancelled_at IS NULL "
                "ORDER BY labeler_name, id",
                (statement_id,),
            )
        )
        if not entries:
            raise StoreError(
                f"statement {statement_id} has no active entries; nothing was saved"
            )
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO payout_batches (statement_id, reference, "
                "method, currency, decimal_places, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    statement_id,
                    ref,
                    how,
                    str(statement["currency"]),
                    places,
                    who,
                    now_iso(),
                ),
            )
            batch_id = int(cursor.lastrowid or 0)
            for entry in entries:
                amount = _pay(
                    Decimal(str(entry["hours"])),
                    Decimal(str(entry["hourly_rate"])),
                    places,
                )
                self.db.execute(
                    "INSERT INTO payout_lines (batch_id, labeler_name, "
                    "amount, status) VALUES (?, ?, ?, 'pending')",
                    (batch_id, str(entry["labeler_name"]), format(amount, "f")),
                )
        return batch_id

    def get_payout_batch(self, batch_id: int) -> PayoutBatchRow | None:
        row = self.db.execute(
            "SELECT * FROM payout_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if row is None:
            return None
        places = int(row["decimal_places"])
        lines: list[PayoutLineRow] = []
        amounts: list[Decimal] = []
        paid_amounts: list[Decimal] = []
        for line in self.db.execute(
            "SELECT * FROM payout_lines WHERE batch_id = ? ORDER BY labeler_name, id",
            (batch_id,),
        ):
            amount = Decimal(str(line["amount"]))
            amounts.append(amount)
            if line["status"] == "paid":
                paid_amounts.append(amount)
            lines.append(
                {
                    "id": int(line["id"]),
                    "labeler_name": str(line["labeler_name"]),
                    "amount": format(exact_quantize(amount, places), "f"),
                    "status": str(line["status"]),
                    "paid_on": line["paid_on"],
                    "paid_by": line["paid_by"],
                    "payment_reference": line["payment_reference"],
                    "pending_reason": line["pending_reason"],
                }
            )
        total = exact_sum(amounts)
        paid = exact_sum(paid_amounts)
        percent = None if total == 0 else format(exact_percent(paid, total), "f")
        return {
            "id": batch_id,
            "statement_id": int(row["statement_id"]),
            "reference": str(row["reference"]),
            "method": str(row["method"]),
            "currency": str(row["currency"]),
            "decimal_places": places,
            "created_by": str(row["created_by"]),
            "created_at": str(row["created_at"]),
            "cancelled_at": row["cancelled_at"],
            "cancelled_by": row["cancelled_by"],
            "cancel_reason": row["cancel_reason"],
            "lines": lines,
            "total": format(exact_quantize(total, places), "f"),
            "paid_total": format(exact_quantize(paid, places), "f"),
            "remaining": format(
                exact_quantize(exact_difference(total, paid), places), "f"
            ),
            "paid_percent": percent,
            "median_line_amount": _median_line_amount(amounts, places),
        }

    def list_payout_batches(self, statement_id: int) -> list[PayoutBatchRow]:
        ids = [
            int(row["id"])
            for row in self.db.execute(
                "SELECT id FROM payout_batches WHERE statement_id = ? ORDER BY id",
                (statement_id,),
            )
        ]
        batches = [self.get_payout_batch(i) for i in ids]
        return [b for b in batches if b is not None]

    def _standing_line(self, batch_id: int, line_id: int) -> sqlite3.Row:
        batch = self.db.execute(
            "SELECT * FROM payout_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if batch is None:
            raise StoreError(
                f"payout batch {batch_id} does not exist; nothing was saved"
            )
        if batch["cancelled_at"]:
            raise StoreError(
                f"payout batch {batch['reference']!r} is cancelled "
                f"({batch['cancel_reason']}); restore it before changing "
                "lines; nothing was saved"
            )
        line = self.db.execute(
            "SELECT * FROM payout_lines WHERE id = ? AND batch_id = ?",
            (line_id, batch_id),
        ).fetchone()
        if line is None:
            raise StoreError(
                f"payout line {line_id} is not in batch "
                f"{batch['reference']!r}; nothing was saved"
            )
        return cast(sqlite3.Row, line)

    def mark_payout_paid(
        self,
        batch_id: int,
        line_id: int,
        paid_on: str,
        paid_by: str,
        payment_reference: str,
    ) -> None:
        line = self._standing_line(batch_id, line_id)
        if line["status"] == "paid":
            raise StoreError(
                f"{line['labeler_name']} is already marked paid "
                f"({line['payment_reference']}); nothing was saved"
            )
        when = recorded_date(paid_on, "the paid date")
        if when is None:
            raise StoreError("the paid date is required; nothing was saved")
        who = _required(paid_by, "who paid it")
        ref = _required(payment_reference, "the payment reference")
        with self.db:
            self.db.execute(
                "UPDATE payout_lines SET status = 'paid', paid_on = ?, "
                "paid_by = ?, payment_reference = ?, "
                "pending_reason = NULL WHERE id = ?",
                (when, who, ref, line_id),
            )

    def mark_payout_pending(
        self, batch_id: int, line_id: int, *, reason: str, actor: str
    ) -> None:
        line = self._standing_line(batch_id, line_id)
        if line["status"] != "paid":
            raise StoreError(
                f"{line['labeler_name']} is not marked paid; nothing was saved"
            )
        why = _required(reason, "why it is pending again")
        _required(actor, "who recorded it")
        with self.db:
            self.db.execute(
                "UPDATE payout_lines SET status = 'pending', "
                "paid_on = NULL, paid_by = NULL, "
                "payment_reference = NULL, pending_reason = ? "
                "WHERE id = ?",
                (why, line_id),
            )

    def cancel_payout_batch(self, batch_id: int, *, reason: str, actor: str) -> None:
        row = self.db.execute(
            "SELECT * FROM payout_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if row is None:
            raise StoreError(
                f"payout batch {batch_id} does not exist; nothing was saved"
            )
        if row["cancelled_at"]:
            raise StoreError(
                f"payout batch {row['reference']!r} is already cancelled; "
                "nothing was saved"
            )
        why = _required(reason, "why cancel the payout batch")
        who = _required(actor, "who recorded it")
        paid = list(
            self.db.execute(
                "SELECT labeler_name, payment_reference FROM payout_lines "
                "WHERE batch_id = ? AND status = 'paid' "
                "ORDER BY labeler_name, id",
                (batch_id,),
            )
        )
        if paid:
            named = ", ".join(
                f"{line['labeler_name']} ({line['payment_reference']})" for line in paid
            )
            raise StoreError(
                f"payout batch {row['reference']!r} has paid lines: "
                f"{named}; mark each paid line pending again with a "
                "reason before cancelling, so nobody is paid twice; "
                "nothing was saved"
            )
        with self.db:
            self.db.execute(
                "UPDATE payout_batches SET cancelled_at = ?, "
                "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
                (now_iso(), who, why, batch_id),
            )

    def restore_payout_batch(self, batch_id: int, *, reason: str, actor: str) -> None:
        row = self.db.execute(
            "SELECT * FROM payout_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if row is None:
            raise StoreError(
                f"payout batch {batch_id} does not exist; nothing was saved"
            )
        if not row["cancelled_at"]:
            raise StoreError(
                f"payout batch {row['reference']!r} is not cancelled; nothing was saved"
            )
        _required(reason, "why restore the payout batch")
        _required(actor, "who recorded it")
        standing = self.db.execute(
            "SELECT reference FROM payout_batches WHERE statement_id = ? "
            "AND cancelled_at IS NULL AND id != ?",
            (int(row["statement_id"]), batch_id),
        ).fetchone()
        if standing is not None:
            raise StoreError(
                f"statement {row['statement_id']} already has a standing "
                f"payout batch ({standing['reference']!r}); nothing "
                "was saved"
            )
        with self.db:
            self.db.execute(
                "UPDATE payout_batches SET cancelled_at = NULL, "
                "cancelled_by = NULL, cancel_reason = NULL WHERE id = ?",
                (batch_id,),
            )

    def payout_batch_csv(self, batch_id: int) -> bytes:
        batch = self.get_payout_batch(batch_id)
        if batch is None:
            raise StoreError(f"payout batch {batch_id} does not exist")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["Reference", _csv_cell(batch["reference"])])
        writer.writerow(["Method", _csv_cell(batch["method"])])
        writer.writerow(["Statement", batch["statement_id"]])
        writer.writerow(
            [
                "Labeler",
                "Amount",
                "Currency",
                "Status",
                "Paid on",
                "Paid by",
                "Payment reference",
            ]
        )
        for line in batch["lines"]:
            writer.writerow(
                [
                    _csv_cell(line["labeler_name"]),
                    line["amount"],
                    _csv_cell(batch["currency"]),
                    line["status"],
                    line["paid_on"] or "",
                    _csv_cell(line["paid_by"] or ""),
                    _csv_cell(line["payment_reference"] or ""),
                ]
            )
        writer.writerow(["Total", batch["total"], _csv_cell(batch["currency"])])
        percent = (
            "undefined"
            if batch["paid_percent"] is None
            else f"{batch['paid_percent']}%"
        )
        writer.writerow(
            ["Paid", batch["paid_total"], _csv_cell(batch["currency"]), percent]
        )
        writer.writerow(["Remaining", batch["remaining"], _csv_cell(batch["currency"])])
        median = batch["median_line_amount"]
        writer.writerow(
            [
                "Median line amount",
                median if median is not None else "undefined",
                _csv_cell(batch["currency"]),
            ]
        )
        return out.getvalue().encode("utf-8")
