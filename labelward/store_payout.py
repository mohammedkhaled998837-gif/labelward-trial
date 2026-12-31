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
Refusals that stop money being paid twice name the amount at
stake. Each copied line keeps the id of the statement entry it
came from: if that entry is cancelled after the batch was
created, the screen, printable sheet, and CSV name the line's
entry cancelled with its reason, and marking the line paid is
refused naming the amount until the entry is restored on the
statement, so a cancelled entry never stays silently payable.
If the whole statement is cancelled after the batch was created,
the screen, printable sheet, and CSV name the statement cancelled
with its reason, and marking any copied line paid is refused
naming the amount until the statement is restored, so a cancelled
statement never stays silently payable through its copied lines.
Lines copied before the entry link existed fall back to the
labeler's entries on the statement: when every one of them is
cancelled, the line is named and refused the same way. The
batch always stands beside the statement total as
it reads now with the exact difference, so correcting the
statement after a payment never lets the copied remaining read as
the corrected amount still owed. Totals and the paid percent are
Decimal over the snapshot lines;
a zero-total batch shows the percent undefined. Beside them stands
the median line amount: the middle snapshot line amount (the mean
of the two middle amounts for an even count, exact Decimal),
after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Paid and pending lines both stand in it,
because both are money this batch owes; a batch with no lines has
no median, undefined and never 0, and no typical-line target is
invented.
"""

from decimal import Decimal, localcontext
from typing import TypedDict

from .store_common import (
    StoreError,
    atomic_press,
    now_iso,
)
from .store_common import required_name as _required
from .store_contract import StoreContract
from .store_payout_actions import StorePayoutActionsMixin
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
    returned_on: str | None
    returned_payment_reference: str | None
    returned_paid_on: str | None
    return_reason: str | None
    first_returned_on: str | None
    first_returned_payment_reference: str | None
    first_returned_paid_on: str | None
    first_return_reason: str | None
    entry_cancel_reason: str | None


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
    statement_cancel_reason: str | None
    statement_total_now: str
    statement_difference: str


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


class StorePayoutMixin(StorePayoutActionsMixin, StoreContract):
    @atomic_press("creating the payout batch")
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
        standing = list(
            self.db.execute(
                "SELECT id, reference FROM payout_batches "
                "WHERE statement_id = ? AND cancelled_at IS NULL ORDER BY id",
                (statement_id,),
            )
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
                "SELECT id, labeler_id, labeler_name, hours, "
                "hourly_rate FROM wage_entries "
                "WHERE statement_id = ? AND cancelled_at IS NULL "
                "ORDER BY labeler_name, id",
                (statement_id,),
            )
        )
        if not entries:
            raise StoreError(
                f"statement {statement_id} has no active entries; nothing was saved"
            )
        amounts = [
            _pay(
                Decimal(str(entry["hours"])),
                Decimal(str(entry["hourly_rate"])),
                places,
            )
            for entry in entries
        ]
        if standing:
            # A correction after payment pays only the difference:
            # what a person is owed now on this statement minus
            # what standing batches already paid that person on
            # this statement, never below zero. The paid money
            # follows the person, not the entry id, so an entry
            # cancelled and written again under a new id is still
            # credited with what its labeler was already paid. A
            # downward correction is overpaid money shown on the
            # statement, never a new payout.
            pending = any(
                Decimal(str(line["amount"])) > 0
                for line in self.db.execute(
                    "SELECT l.amount FROM payout_lines l "
                    "JOIN payout_batches b ON b.id = l.batch_id "
                    "WHERE b.statement_id = ? AND b.cancelled_at IS NULL "
                    "AND l.status = 'pending'",
                    (statement_id,),
                )
            )
            if pending:
                raise StoreError(
                    f"statement {statement_id} already has a standing "
                    f"payout batch ({standing[-1]['reference']!r}) with "
                    "unpaid lines; pay or cancel it before creating "
                    "another, so nobody is paid twice; nothing was saved"
                )
            # The person is the labeler id, not the name snapshot:
            # a name corrected between payment and rewriting the
            # entry must not lose the paid credit. Old lines with
            # no entry link fall back to the name snapshot on an
            # entry of this statement, cancelled ones included
            # (they still carry the old name and her id), with
            # standing entries taking precedence.
            id_by_name = {
                str(row["labeler_name"]): int(row["labeler_id"])
                for row in self.db.execute(
                    "SELECT labeler_name, labeler_id FROM wage_entries "
                    "WHERE statement_id = ? AND cancelled_at IS NOT NULL",
                    (statement_id,),
                )
            }
            id_by_name.update(
                {
                    str(entry["labeler_name"]): int(entry["labeler_id"])
                    for entry in entries
                }
            )
            paid_by_person: dict[str, Decimal] = {}
            for line in self.db.execute(
                "SELECT l.labeler_name, l.amount, e.labeler_id "
                "FROM payout_lines l "
                "JOIN payout_batches b ON b.id = l.batch_id "
                "LEFT JOIN wage_entries e ON e.id = l.entry_id "
                "WHERE b.statement_id = ? AND b.cancelled_at IS NULL "
                "AND l.status = 'paid'",
                (statement_id,),
            ):
                labeler_id = line["labeler_id"]
                if labeler_id is None:
                    labeler_id = id_by_name.get(str(line["labeler_name"]))
                key = (
                    f"id:{int(labeler_id)}"
                    if labeler_id is not None
                    else f"name:{line['labeler_name']}"
                )
                paid_by_person[key] = paid_by_person.get(key, Decimal(0)) + Decimal(
                    str(line["amount"])
                )
            owed_by_person: dict[str, Decimal] = {}
            for entry, amount in zip(entries, amounts, strict=True):
                key = f"id:{int(entry['labeler_id'])}"
                owed_by_person[key] = owed_by_person.get(key, Decimal(0)) + amount
            still_owed: dict[str, Decimal] = {}
            for key, owed in owed_by_person.items():
                difference = exact_difference(owed, paid_by_person.get(key, Decimal(0)))
                still_owed[key] = (
                    difference if difference > 0 else Decimal(0).quantize(difference)
                )
            differences = []
            for entry, amount in zip(entries, amounts, strict=True):
                key = f"id:{int(entry['labeler_id'])}"
                line_amount = min(amount, still_owed[key])
                still_owed[key] = exact_difference(still_owed[key], line_amount)
                differences.append(line_amount)
            if not any(diff > 0 for diff in differences):
                # Derive the refusal from the statement difference,
                # not only the active entries: a cancelled entry
                # that was already paid is no longer active, so its
                # paid amount would vanish from the differences
                # above and the refusal would falsely read paid in
                # full at 0.00. Copied total minus the active total
                # now counts downward corrections and cancelled
                # paid entries alike, exactly as the statement
                # shows its correction difference.
                copied_total = exact_sum(
                    Decimal(str(line["amount"]))
                    for line in self.db.execute(
                        "SELECT l.amount FROM payout_lines l "
                        "JOIN payout_batches b ON b.id = l.batch_id "
                        "WHERE b.statement_id = ? "
                        "AND b.cancelled_at IS NULL",
                        (statement_id,),
                    )
                )
                total_now = exact_sum(amounts)
                overpaid = exact_quantize(
                    exact_difference(copied_total, total_now), places
                )
                if overpaid > 0:
                    difference = exact_quantize(
                        exact_difference(total_now, copied_total), places
                    )
                    raise StoreError(
                        f"statement {statement_id} was corrected down: "
                        f"{format(overpaid, 'f')} "
                        f"{statement['currency']} was overpaid "
                        f"(correction difference "
                        f"{format(difference, 'f')}) and is "
                        "shown on the statement; no payout was created; "
                        "nothing was saved"
                    )
                raise StoreError(
                    f"statement {statement_id} is already paid in "
                    "full; the correction difference is 0.00 and no "
                    "payout was created; nothing was saved"
                )
            amounts = [
                diff if diff > 0 else Decimal(0).quantize(diff) for diff in differences
            ]
        with self.atomic("saving the payout change"):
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
            for entry, amount in zip(entries, amounts, strict=True):
                self.db.execute(
                    "INSERT INTO payout_lines (batch_id, entry_id, "
                    "labeler_name, amount, status) "
                    "VALUES (?, ?, ?, ?, 'pending')",
                    (
                        batch_id,
                        int(entry["id"]),
                        str(entry["labeler_name"]),
                        format(amount, "f"),
                    ),
                )
        return batch_id

    def _entry_cancel_reason(
        self, statement_id: int, entry_id: int | None, labeler_name: str
    ) -> str | None:
        """Why the statement entry behind a copied line is cancelled.

        Lines copied before the entry link existed carry no entry
        id; for those, the labeler's entries on the statement stand
        in, and only when every one of them is cancelled is the
        line treated as cancelled, so a labeler with a standing
        entry is never blocked by an unrelated cancelled one.
        """
        if entry_id is not None:
            entry = self.db.execute(
                "SELECT cancelled_at, cancel_reason FROM wage_entries WHERE id = ?",
                (entry_id,),
            ).fetchone()
            if entry is not None and entry["cancelled_at"]:
                return str(entry["cancel_reason"])
            return None
        entries = list(
            self.db.execute(
                "SELECT cancelled_at, cancel_reason FROM wage_entries "
                "WHERE statement_id = ? AND labeler_name = ? ORDER BY id",
                (statement_id, labeler_name),
            )
        )
        if entries and all(entry["cancelled_at"] for entry in entries):
            return str(entries[0]["cancel_reason"])
        return None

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
                    "returned_on": line["returned_on"],
                    "returned_payment_reference": line["returned_payment_reference"],
                    "returned_paid_on": line["returned_paid_on"],
                    "return_reason": line["return_reason"],
                    "first_returned_on": line["first_returned_on"],
                    "first_returned_payment_reference": line[
                        "first_returned_payment_reference"
                    ],
                    "first_returned_paid_on": line["first_returned_paid_on"],
                    "first_return_reason": line["first_return_reason"],
                    "entry_cancel_reason": self._entry_cancel_reason(
                        int(row["statement_id"]),
                        None if line["entry_id"] is None else int(line["entry_id"]),
                        str(line["labeler_name"]),
                    ),
                }
            )
        total = exact_sum(amounts)
        paid = exact_sum(paid_amounts)
        statement_now = exact_sum(
            _pay(
                Decimal(str(entry["hours"])), Decimal(str(entry["hourly_rate"])), places
            )
            for entry in self.db.execute(
                "SELECT hours, hourly_rate FROM wage_entries "
                "WHERE statement_id = ? AND cancelled_at IS NULL",
                (int(row["statement_id"]),),
            )
        )
        statement = self.db.execute(
            "SELECT cancelled_at, cancel_reason FROM wage_statements WHERE id = ?",
            (int(row["statement_id"]),),
        ).fetchone()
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
            "statement_cancel_reason": (
                str(statement["cancel_reason"])
                if statement is not None and statement["cancelled_at"]
                else None
            ),
            "statement_total_now": format(exact_quantize(statement_now, places), "f"),
            "statement_difference": format(
                exact_quantize(exact_difference(statement_now, total), places), "f"
            ),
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
