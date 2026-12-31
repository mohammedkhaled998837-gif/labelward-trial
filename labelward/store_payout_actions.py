"""Payout line actions split from store_payout.py; behavior unchanged.

Marking a copied line paid or pending, cancelling and restoring a
batch, and the batch CSV. Creation and reading stay in
store_payout.py; this mixin is combined into the same store class.
"""

import io
import sqlite3
from decimal import Decimal
from typing import TYPE_CHECKING, cast

from .csv_writer import csv_writer
from .store_common import (
    StoreError,
    _csv_cell,
    actual_date,
    atomic_press,
    entry_date,
    now_iso,
    recorded_date,
)
from .store_common import required_name as _required
from .store_contract import StoreContract
from .store_wages import exact_quantize

if TYPE_CHECKING:
    from .store_payout import PayoutBatchRow


class StorePayoutActionsMixin(StoreContract):
    if TYPE_CHECKING:

        def _entry_cancel_reason(
            self, statement_id: int, entry_id: int | None, labeler_name: str
        ) -> str | None: ...

        def get_payout_batch(self, batch_id: int) -> PayoutBatchRow | None: ...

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

    @atomic_press("marking the payout line paid")
    def mark_payout_paid(
        self,
        batch_id: int,
        line_id: int,
        paid_on: str,
        paid_by: str,
        payment_reference: str,
    ) -> None:
        line = self._standing_line(batch_id, line_id)
        if line["status"] == "deducted":
            raise StoreError(
                f"{line['labeler_name']}'s {line['amount']} line is an "
                "overpaid deduction, not a payment; it settles when "
                "their own line in this batch is marked paid; "
                "nothing was saved"
            )
        if line["status"] == "paid":
            batch = self.db.execute(
                "SELECT currency, decimal_places FROM payout_batches WHERE id = ?",
                (batch_id,),
            ).fetchone()
            amount = format(
                exact_quantize(
                    Decimal(str(line["amount"])), int(batch["decimal_places"])
                ),
                "f",
            )
            raise StoreError(
                f"{line['labeler_name']} is already marked paid "
                f"({line['payment_reference']}): {amount} "
                f"{batch['currency']} already paid; nothing was saved"
            )
        batch = self.db.execute(
            "SELECT statement_id, currency, decimal_places "
            "FROM payout_batches WHERE id = ?",
            (batch_id,),
        ).fetchone()
        statement = self.db.execute(
            "SELECT cancelled_at, cancel_reason FROM wage_statements WHERE id = ?",
            (int(batch["statement_id"]),),
        ).fetchone()
        if statement is not None and statement["cancelled_at"]:
            amount = format(
                exact_quantize(
                    Decimal(str(line["amount"])), int(batch["decimal_places"])
                ),
                "f",
            )
            raise StoreError(
                f"pay statement {batch['statement_id']} is cancelled "
                f"({statement['cancel_reason']}), so {line['labeler_name']}'s "
                f"copied {amount} {batch['currency']} is not payable; "
                "restore the statement first if the money is still owed; "
                "nothing was saved"
            )
        cancel_reason = (
            None
            if line["deduction_statement_id"] is not None
            else self._entry_cancel_reason(
                int(batch["statement_id"]),
                None if line["entry_id"] is None else int(line["entry_id"]),
                str(line["labeler_name"]),
            )
        )
        if cancel_reason is not None:
            amount = format(
                exact_quantize(
                    Decimal(str(line["amount"])), int(batch["decimal_places"])
                ),
                "f",
            )
            raise StoreError(
                f"{line['labeler_name']}'s statement entry is cancelled "
                f"({cancel_reason}), so the copied {amount} "
                f"{batch['currency']} is not payable; restore the entry "
                "on the statement first if the money is still owed; "
                "nothing was saved"
            )
        when = recorded_date(paid_on, "the paid date")
        if when is None:
            raise StoreError("the paid date is required; nothing was saved")
        statement = self.db.execute(
            "SELECT period_start, period_end FROM wage_statements WHERE id = ?",
            (int(batch["statement_id"]),),
        ).fetchone()
        if statement is not None and when < str(statement["period_end"]):
            raise StoreError(
                f"the paid date {when} is before the wage period "
                f"{statement['period_start']}..{statement['period_end']} "
                "ends, so hours later in the period would be missed; "
                "pay on or after the period end; nothing was saved"
            )
        actual_date(when, "the paid date")
        who = _required(paid_by, "who paid it")
        ref = _required(payment_reference, "the payment reference")
        # A returned reference is dead for every line, always: the
        # money came back, so that transfer settles nothing again.
        returned = self.db.execute(
            "SELECT labeler_name, amount FROM payout_lines "
            "WHERE returned_payment_reference = ? "
            "OR first_returned_payment_reference = ? ORDER BY id LIMIT 1",
            (ref, ref),
        ).fetchone()
        if returned is not None:
            raise StoreError(
                f"payment reference {ref!r} was returned on "
                f"{returned['labeler_name']}'s {returned['amount']} line; "
                "a returned reference cannot settle any line again; "
                "use the new payment's own reference; nothing was saved"
            )
        # One bank transfer pays many people in one batch on one day:
        # the same reference on the same paid date in this batch is
        # that one transfer. In another batch, or on a different
        # paid date, it is a different payment reusing the reference.
        used = self.db.execute(
            "SELECT labeler_name, amount, status, batch_id, paid_on "
            "FROM payout_lines WHERE payment_reference = ? AND id != ? "
            "ORDER BY id",
            (ref, line_id),
        ).fetchall()
        conflict = next(
            (
                row
                for row in used
                if int(row["batch_id"]) != batch_id
                or row["paid_on"] != when
                or row["status"] != "paid"
            ),
            None,
        )
        if conflict is not None:
            raise StoreError(
                f"payment reference {ref!r} was already used for "
                f"{conflict['labeler_name']}'s {conflict['amount']} line "
                f"({conflict['status']}, paid {conflict['paid_on']}); "
                "one reference settles lines of one batch on one paid "
                "date only; use the new payment's own reference; "
                "nothing was saved"
            )
        with self.atomic("saving the payout change"):
            self.db.execute(
                "UPDATE payout_lines SET status = 'paid', paid_on = ?, "
                "paid_by = ?, payment_reference = ?, "
                "pending_reason = NULL WHERE id = ?",
                (when, who, ref, line_id),
            )

    @atomic_press("marking the payout line pending")
    def mark_payout_pending(
        self,
        batch_id: int,
        line_id: int,
        *,
        reason: str,
        actor: str,
        returned_on: str | None = None,
    ) -> None:
        line = self._standing_line(batch_id, line_id)
        if line["status"] != "paid":
            raise StoreError(
                f"{line['labeler_name']} is not marked paid; nothing was saved"
            )
        why = _required(reason, "why it is pending again")
        _required(actor, "who recorded it")
        returned = actual_date(returned_on, "the returned date") or entry_date()
        if line["paid_on"] and returned < str(line["paid_on"]):
            raise StoreError(
                f"the returned date {returned} is before the paid "
                f"date {line['paid_on']}; nothing was saved"
            )
        with self.atomic("saving the payout change"):
            self.db.execute(
                # The first return is kept beside the latest one, so
                # a second return never erases when and why the money
                # first came back, or which reference it came back on.
                "UPDATE payout_lines SET status = 'pending', "
                "pending_reason = ?, "
                "returned_on = ?, returned_payment_reference = ?, "
                "returned_paid_on = ?, return_reason = ?, "
                "first_returned_on = COALESCE(first_returned_on, returned_on, ?), "
                "first_returned_payment_reference = "
                "COALESCE(first_returned_payment_reference, "
                "returned_payment_reference, ?), "
                "first_returned_paid_on = "
                "COALESCE(first_returned_paid_on, returned_paid_on, ?), "
                "first_return_reason = COALESCE(first_return_reason, return_reason, ?) "
                "WHERE id = ?",
                (
                    why,
                    returned,
                    line["payment_reference"],
                    line["paid_on"],
                    why,
                    returned,
                    line["payment_reference"],
                    line["paid_on"],
                    why,
                    line_id,
                ),
            )

    @atomic_press("cancelling the payout batch")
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
                "SELECT labeler_name, amount, payment_reference FROM payout_lines "
                "WHERE batch_id = ? AND status = 'paid' "
                "ORDER BY labeler_name, id",
                (batch_id,),
            )
        )
        if paid:
            places = int(row["decimal_places"])
            named = ", ".join(
                f"{line['labeler_name']} "
                f"{format(exact_quantize(Decimal(str(line['amount'])), places), 'f')} "
                f"{row['currency']} ({line['payment_reference']})"
                for line in paid
            )
            raise StoreError(
                f"payout batch {row['reference']!r} has paid lines: "
                f"{named}; mark each paid line pending again with a "
                "reason before cancelling, so nobody is paid twice; "
                "nothing was saved"
            )
        with self.atomic("saving the payout change"):
            self.db.execute(
                "UPDATE payout_batches SET cancelled_at = ?, "
                "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
                (now_iso(), who, why, batch_id),
            )

    @atomic_press("restoring the payout batch")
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
        for line in self.db.execute(
            "SELECT * FROM payout_lines WHERE batch_id = ? "
            "AND deduction_statement_id IS NOT NULL",
            (batch_id,),
        ):
            taken = self.db.execute(
                "SELECT b.reference FROM payout_lines l "
                "JOIN payout_batches b ON b.id = l.batch_id "
                "WHERE b.cancelled_at IS NULL AND l.batch_id != ? "
                "AND l.deduction_statement_id = ? "
                "AND l.deduction_labeler_id = ? "
                "AND (substr(l.amount, 1, 1) = '-') = "
                "(substr(?, 1, 1) = '-') ORDER BY b.id LIMIT 1",
                (
                    batch_id,
                    line["deduction_statement_id"],
                    line["deduction_labeler_id"],
                    line["amount"],
                ),
            ).fetchone()
            if taken is not None:
                raise StoreError(
                    f"restoring {row['reference']!r} would deduct "
                    f"{line['labeler_name']}'s overpaid amount on "
                    f"statement #{line['deduction_statement_id']} "
                    f"twice: batch {taken['reference']!r} already "
                    "carries that deduction; cancel that batch "
                    "first; nothing was saved"
                )
        with self.atomic("saving the payout change"):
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
        writer = csv_writer(out, lineterminator="\n")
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
                "Returned on",
                "Returned payment reference",
                "Returned paid on",
                "Return reason",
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
                    line["returned_on"] or "",
                    _csv_cell(line["returned_payment_reference"] or ""),
                    line["returned_paid_on"] or "",
                    _csv_cell(line["return_reason"] or ""),
                ]
            )
        for line in batch["lines"]:
            if line["first_returned_on"] and (
                line["first_returned_on"] != line["returned_on"]
                or line["first_returned_payment_reference"]
                != line["returned_payment_reference"]
            ):
                writer.writerow(
                    [
                        "First return",
                        _csv_cell(line["labeler_name"]),
                        line["first_returned_on"],
                        _csv_cell(line["first_returned_payment_reference"] or ""),
                        line["first_returned_paid_on"] or "",
                        _csv_cell(line["first_return_reason"] or ""),
                    ]
                )
            if line["status"] == "deducted":
                writer.writerow(
                    [
                        "Overpaid deduction",
                        _csv_cell(line["labeler_name"]),
                        line["amount"],
                        line["deduction_statement_id"],
                        line["deduction_date"] or "",
                    ]
                )
            if line["entry_cancel_reason"] is not None:
                writer.writerow(
                    [
                        "Statement entry cancelled",
                        _csv_cell(line["labeler_name"]),
                        _csv_cell(line["entry_cancel_reason"]),
                    ]
                )
        if batch["statement_cancel_reason"] is not None:
            writer.writerow(
                [
                    "Statement cancelled",
                    _csv_cell(batch["statement_cancel_reason"]),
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
        writer.writerow(
            [
                "Statement total now",
                batch["statement_total_now"],
                _csv_cell(batch["currency"]),
            ]
        )
        writer.writerow(
            [
                "Difference (statement now - batch total)",
                batch["statement_difference"],
                _csv_cell(batch["currency"]),
            ]
        )
        median = batch["median_line_amount"]
        writer.writerow(
            [
                "Median line amount",
                median if median is not None else "undefined",
                _csv_cell(batch["currency"]),
            ]
        )
        return out.getvalue().encode("utf-8")
