"""Payout batch screen: snapshot lines, pending/paid tracking.

The copied total always stands beside the statement total as it
reads now and the exact difference between them, on the screen,
the printable sheet, and the CSV alike, so a correction made
after a payment cannot leave the copied remaining reading as the
corrected amount still owed.
"""

from typing import TYPE_CHECKING, Protocol

from ..store_payout import PayoutBatchRow, PayoutLineRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import register_reason_form


def _returned_text(line: PayoutLineRow) -> str:
    """Latest return beside the first, so a second return never
    erases when and why the money first came back."""
    if not line["returned_on"]:
        return ""
    text = (
        f"; returned {esc(line['returned_on'])} "
        f"({esc(line['returned_payment_reference'])}, "
        f"originally paid {esc(line['returned_paid_on'])})"
    )
    if line["return_reason"]:
        text += f": {esc(line['return_reason'])}"
    if line["first_returned_on"] and (
        line["first_returned_on"] != line["returned_on"]
        or line["first_returned_payment_reference"]
        != line["returned_payment_reference"]
    ):
        text += (
            f"; first returned {esc(line['first_returned_on'])} "
            f"({esc(line['first_returned_payment_reference'])}, "
            f"originally paid {esc(line['first_returned_paid_on'])})"
        )
        if line["first_return_reason"]:
            text += f": {esc(line['first_return_reason'])}"
    return text


def _deduction_text(line: PayoutLineRow) -> str:
    if line["status"] != "deducted":
        return ""
    return (
        f"deducted {esc(line['deduction_date'])}: overpaid on "
        f"pay statement #{line['deduction_statement_id']}, "
        "settled when this labeler's line here is paid"
    )


class PayoutStore(Protocol):
    def get_payout_batch(self, batch_id: int) -> PayoutBatchRow | None: ...

    def list_payout_batches(self, statement_id: int) -> list[PayoutBatchRow]: ...


class PayoutPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> PayoutStore: ...

    def payout_batch_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_payout_batch(batch_id)
        if batch is None:
            return None
        rows = ""
        for line in batch["lines"]:
            if line["status"] == "paid":
                standing = (
                    f"paid {esc(line['paid_on'])} by {esc(line['paid_by'])} "
                    f"({esc(line['payment_reference'])})"
                )
                actions = self.form(
                    f"/payout/{batch_id}/lines/{line['id']}/pending",
                    "<label>Return reason "
                    '<input name="reason" required></label> '
                    "<label>Returned on (YYYY-MM-DD) "
                    '<input name="returned_on" type="date" required></label> '
                    '<label>Recorded by <input name="actor" required></label>',
                    "Mark pending",
                )
            elif line["status"] == "deducted":
                standing = _deduction_text(line)
            else:
                standing = "pending"
                if line["pending_reason"]:
                    standing += f": {esc(line['pending_reason'])}"
            standing += _returned_text(line)
            if line["status"] == "deducted":
                actions = ""
            elif line["status"] != "paid":
                actions = self.form(
                    f"/payout/{batch_id}/lines/{line['id']}/paid",
                    "<label>Paid on (YYYY-MM-DD) "
                    '<input name="paid_on" type="date" required></label> '
                    '<label>Paid by <input name="paid_by" required></label> '
                    "<label>Payment reference "
                    '<input name="payment_reference" required></label>',
                    "Mark paid",
                )
            if line["entry_cancel_reason"]:
                standing += (
                    f"; statement entry cancelled: {esc(line['entry_cancel_reason'])}"
                )
            rows += (
                f"<tr><td>{esc(line['labeler_name'])}</td>"
                f"<td>{line['amount']}</td><td>{standing}</td>"
                f"<td>{actions}</td></tr>"
            )
        percent = (
            "undefined"
            if batch["paid_percent"] is None
            else f"{batch['paid_percent']}%"
        )
        median = batch["median_line_amount"]
        median_text = (
            "undefined" if median is None else f"{median} {esc(batch['currency'])}"
        )
        statement_cancelled_block = ""
        if batch["statement_cancel_reason"]:
            statement_cancelled_block = (
                '<p class="warn">The pay statement is cancelled: '
                f"{esc(batch['statement_cancel_reason'])}. Its copied "
                "lines are not payable until the statement is "
                "restored.</p>"
            )
        if batch["cancelled_at"]:
            standing_block = (
                f'<p class="warn">This payout batch is cancelled: '
                f"{esc(batch['cancel_reason'])} "
                f"(by {esc(batch['cancelled_by'])}).</p>"
                + register_reason_form(
                    self.form,
                    f"/payout/{batch_id}/restore",
                    "restore",
                    "Restore payout batch",
                )
            )
        else:
            standing_block = self.form(
                f"/payout/{batch_id}/cancel",
                '<label>Why cancel <input name="reason" required></label> '
                '<label>Recorded by <input name="actor" required></label>',
                "Cancel payout batch",
            )
        body = f"""
        <p>Payout batch {esc(batch["reference"])} by
        {esc(batch["method"])}, from
        <a href="/wages/{batch["statement_id"]}">pay statement
        #{batch["statement_id"]}</a>. Amounts are copied from the
        statement when the batch is created; correcting the statement
        afterwards does not move them.
        <a href="/payout/{batch_id}.csv">Payout batch (CSV)</a>, or
        open the <a href="/payout/{batch_id}/print">Printable payout
        batch sheet</a>.</p>
        <p>Total {batch["total"]} {esc(batch["currency"])},
        paid {batch["paid_total"]} ({percent}),
        remaining {batch["remaining"]},
        median line amount {median_text} — the middle line amount
        (the mean of the two middle amounts for an even count),
        paid and pending lines both standing in it, after the
        NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
        Measures of Location; no typical-line target is invented.</p>
        <p>Statement total now {batch["statement_total_now"]}
        {esc(batch["currency"])}, difference (statement now - batch
        total) {batch["statement_difference"]}
        {esc(batch["currency"])}: correcting the statement after
        this batch was created does not move the copied amounts
        above, and the difference is still to settle outside this
        batch.</p>
        {statement_cancelled_block}
        <table><tr><th>Labeler</th>
        <th>Amount ({esc(batch["currency"])})</th><th>Standing</th>
        <th>Track</th></tr>{rows}</table>
        {standing_block}
        """
        return self.page(f"Payout batch {batch['reference']}", body, message, error)

    def payout_batch_print_page(self, batch_id: int) -> bytes | None:
        """The payout batch as a clean printed sheet: the same batch
        as the screen and CSV, no form or navigation. A cancelled
        batch prints named cancelled; a zero-total batch shows the
        paid percent undefined, never 0."""
        batch = self.store.get_payout_batch(batch_id)
        if batch is None:
            return None
        rows = ""
        for line in batch["lines"]:
            if line["status"] == "paid":
                standing = (
                    f"paid {esc(line['paid_on'])} by {esc(line['paid_by'])} "
                    f"({esc(line['payment_reference'])})"
                )
            elif line["status"] == "deducted":
                standing = _deduction_text(line)
            else:
                standing = "pending"
                if line["pending_reason"]:
                    standing += f": {esc(line['pending_reason'])}"
            standing += _returned_text(line)
            if line["entry_cancel_reason"]:
                standing += (
                    f"; statement entry cancelled: {esc(line['entry_cancel_reason'])}"
                )
            rows += (
                f"<tr><td>{esc(line['labeler_name'])}</td>"
                f"<td>{line['amount']}</td><td>{standing}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="3">No payout lines.</td></tr>'
        percent = (
            "undefined"
            if batch["paid_percent"] is None
            else f"{batch['paid_percent']}%"
        )
        median = batch["median_line_amount"]
        median_text = (
            "undefined" if median is None else f"{median} {esc(batch['currency'])}"
        )
        cancelled = ""
        if batch["statement_cancel_reason"]:
            cancelled += (
                "<p>The pay statement is cancelled: "
                f"{esc(batch['statement_cancel_reason'])}. Its copied "
                "lines are not payable until the statement is "
                "restored.</p>"
            )
        if batch["cancelled_at"]:
            cancelled += (
                f"<p>This payout batch is cancelled: "
                f"{esc(batch['cancel_reason'])} "
                f"(by {esc(batch['cancelled_by'])}).</p>"
            )
        body = (
            print_head(f"Payout batch {esc(batch['reference'])} sheet", "56rem")
            + f"""<p class="no-print"><a href="/payout/{batch_id}">Back to payout
batch</a> <a href="/payout/{batch_id}.csv">Payout batch (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Payout batch {esc(batch["reference"])}</h1>
<p>By {esc(batch["method"])}, from pay statement
#{batch["statement_id"]}. Amounts are copied from the statement
when the batch is created; correcting the statement afterwards
does not move them.</p>
{cancelled}
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Total</td><td>{batch["total"]} {esc(batch["currency"])}</td></tr>
<tr><td>Paid</td><td>{batch["paid_total"]} {esc(batch["currency"])}
({percent})</td></tr>
<tr><td>Remaining</td><td>{batch["remaining"]}
{esc(batch["currency"])}</td></tr>
<tr><td>Statement total now</td><td>{batch["statement_total_now"]}
{esc(batch["currency"])}</td></tr>
<tr><td>Difference (statement now - batch total)</td>
<td>{batch["statement_difference"]} {esc(batch["currency"])}</td></tr>
<tr><td>Median line amount</td><td>{median_text}</td></tr>
</table>
<p>The median line amount is the middle line amount (the mean of
the two middle amounts for an even count), paid and pending lines
both standing in it, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location; no typical-line
target is invented, and a batch with no lines shows it
undefined, never 0.</p>
<h2>Lines</h2>
<table><tr><th>Labeler</th>
<th>Amount ({esc(batch["currency"])})</th><th>Standing</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
