"""Wage statement screen and its print view."""

from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from ..store_batches_labelers import LabelerRow
from ..store_common import StoreError
from ..store_payout import PayoutBatchRow
from ..store_wages import WageHistoryRow, WageStatementRow
from ..store_wages_read import median_hourly_rate_text
from .common import esc
from .print_style import print_head, print_sign_footer
from .register_common import register_reason_form
from .wages_corrections import WagesCorrectionsPagesMixin
from .wages_corrections import (
    median_wage_corrections_per_entry as median_wage_corrections_per_entry,
)


class WagesStore(Protocol):
    """The store surface the wages pages use."""

    def list_wage_statements(self) -> list[WageStatementRow]: ...

    def get_wage_statement(self, statement_id: int) -> WageStatementRow | None: ...

    def list_labelers(self) -> list[LabelerRow]: ...

    def wage_entry_history(self, entry_id: int) -> list[WageHistoryRow]: ...

    def list_payout_batches(self, statement_id: int) -> list[PayoutBatchRow]: ...

    def wage_statement_missing_labelers(self, statement_id: int) -> list[str]: ...


def _copied_note(statement: WageStatementRow) -> str:
    """March stays March: after a payout copy, a later correction
    must not silently rewrite the copied month. The copied total
    and the exact correction difference stand beside the current
    total on screen, print, and CSV alike."""
    if statement["copied_total"] is None:
        return ""
    return (
        f"<p>Copied into payout batch total "
        f"{statement['copied_total']} {esc(statement['currency'])}; "
        f"correction difference since copy "
        f"{statement['correction_difference']} "
        f"{esc(statement['currency'])}; total now "
        f"{statement['total_pay']} {esc(statement['currency'])}.</p>"
    )


def _median_rate_note(statement: WageStatementRow) -> str:
    text = median_hourly_rate_text(
        [
            Decimal(entry["hourly_rate"])
            for entry in statement["entries"]
            if not entry["cancelled_at"]
        ]
    )
    return (
        f"<p>Median hourly rate: {text} (the middle recorded rate "
        "of the active entries, mean of the two middle rates for "
        "an even count, each active entry weighted equally, after "
        "NIST/SEMATECH e-Handbook 1.3.5.1; cancelled entries stay "
        "outside, no active entry is undefined, and no typical "
        "rate is set).</p>"
    )


def _cancelled_note(statement: WageStatementRow, excluded_from: str) -> str:
    """Name every cancelled entry the total excludes, with its
    reason, so an unpaid labeler is never an anonymous count on
    the screen or the printed statement."""
    cancelled = [e for e in statement["entries"] if e["cancelled_at"]]
    if not cancelled:
        return ""
    listed = "; ".join(
        f"{esc(entry['labeler_name'])} "
        f"({esc(entry['cancel_reason'])}, by {esc(entry['cancelled_by'])})"
        for entry in cancelled
    )
    return (
        f"<p>{len(cancelled)} cancelled entr"
        + ("y is" if len(cancelled) == 1 else "ies are")
        + f" excluded from {excluded_from}: {listed}.</p>"
    )


def _missing_note(names: list[str]) -> str:
    """Name registered labelers with no entry in this statement,
    so the total never excludes anyone silently."""
    if not names:
        return ""
    listed = ", ".join(esc(name) for name in names)
    return (
        f"<p>{listed} "
        + ("has" if len(names) == 1 else "have")
        + " no entry in this statement, so "
        + ("is" if len(names) == 1 else "are")
        + " not in the total.</p>"
    )


class WagesStatementPagesMixin(WagesCorrectionsPagesMixin):
    if TYPE_CHECKING:

        @property
        def store(self) -> WagesStore: ...

    def wage_statement_page(
        self,
        statement_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        statement = self.store.get_wage_statement(statement_id)
        if statement is None:
            return None
        rows = ""
        for entry in statement["entries"]:
            if entry["cancelled_at"]:
                standing = (
                    f"cancelled: {esc(entry['cancel_reason'])} "
                    f"(by {esc(entry['cancelled_by'])})"
                )
                actions = register_reason_form(
                    self.form,
                    f"/wages/{statement_id}/entries/{entry['id']}/restore",
                    "restore",
                    "Restore entry",
                )
            else:
                standing = "active"
                actions = self.form(
                    f"/wages/{statement_id}/entries/{entry['id']}/correct",
                    f'<input type="hidden" name="expected_hours" '
                    f'value="{esc(entry["hours"])}">'
                    f'<input type="hidden" name="expected_hourly_rate" '
                    f'value="{esc(entry["hourly_rate"])}">'
                    "<label>Hours "
                    f'<input name="hours" value="{esc(entry["hours"])}" '
                    "required></label> "
                    "<label>Hourly rate "
                    f'<input name="hourly_rate" '
                    f'value="{esc(entry["hourly_rate"])}" required></label> '
                    '<label>Why correct <input name="reason" required></label> '
                    '<label>Recorded by <input name="actor" required></label>',
                    "Correct hours/rate",
                ) + self.form(
                    f"/wages/{statement_id}/entries/{entry['id']}/cancel",
                    '<label>Why cancel <input name="reason" required></label> '
                    '<label>Recorded by <input name="actor" required></label>',
                    "Cancel entry",
                )
            rows += (
                f"<tr><td>{esc(entry['labeler_name'])}</td>"
                f"<td>{entry['hours']}</td>"
                f"<td>{entry['hourly_rate']}</td>"
                f"<td>{entry['pay']}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="6">No entries yet.</td></tr>'
        history_items = ""
        for entry in statement["entries"]:
            for change in self.store.wage_entry_history(entry["id"]):
                history_items += (
                    f"<li>{esc(entry['labeler_name'])}: "
                    f"{esc(change['old_hours'])} h x "
                    f"{esc(change['old_hourly_rate'])} -&gt; "
                    f"{esc(change['new_hours'])} h x "
                    f"{esc(change['new_hourly_rate'])} — "
                    f"{esc(change['reason'])} "
                    f"(by {esc(change['actor'])})</li>"
                )
        history_block = (
            "<h2>Correction history</h2>"
            + (
                f"<ul>{history_items}</ul>"
                if history_items
                else "<p>No entry has been corrected yet.</p>"
            )
            + f'<p><a href="/wages/{statement_id}/corrections/print">'
            "Printable wage corrections</a> "
            f'<a href="/wages/{statement_id}/corrections.csv">'
            "Wage corrections (CSV)</a></p>"
        )
        options = "".join(
            f'<option value="{entry["id"]}">{esc(entry["name"])}</option>'
            for entry in self.store.list_labelers()
        )
        cancelled_note = _cancelled_note(statement, "the totals and the export")
        if statement["cancelled_at"]:
            standing_block = (
                f'<p class="warn">This statement is cancelled: '
                f"{esc(statement['cancel_reason'])} "
                f"(by {esc(statement['cancelled_by'])}). "
                "The export refuses until it is restored.</p>"
                + register_reason_form(
                    self.form,
                    f"/wages/{statement_id}/restore",
                    "restore",
                    "Restore statement",
                )
            )
        else:
            standing_block = self.form(
                f"/wages/{statement_id}/cancel",
                '<label>Why cancel <input name="reason" required></label> '
                '<label>Recorded by <input name="actor" required></label>',
                "Cancel statement",
            )
        payout_items = "".join(
            f'<li><a href="/payout/{b["id"]}">Payout batch '
            f"{esc(b['reference'])}</a> by {esc(b['method'])}: "
            f"paid {b['paid_total']} of {b['total']} "
            f"{esc(b['currency'])}, remaining {b['remaining']}"
            + (" (cancelled)" if b["cancelled_at"] else "")
            + "".join(
                f"; deduction {esc(line['labeler_name'])} "
                f"{line['amount']} {esc(b['currency'])} overpaid on "
                f"statement #{line['deduction_statement_id']}, "
                f"dated {esc(line['deduction_date'])}"
                for line in b["lines"]
                if line["status"] == "deducted"
            )
            + "</li>"
            for b in self.store.list_payout_batches(statement_id)
        )
        payout_block = (
            f'<p><a href="/wages/{statement_id}/payouts/print">'
            "Printable payout batches</a> "
            f'<a href="/wages/{statement_id}/payouts.csv">'
            "Payout batches (CSV)</a></p>"
            + (f"<ul>{payout_items}</ul>" if payout_items else "")
            + self.form(
                f"/wages/{statement_id}/payout",
                "<label>Batch reference (yours) "
                '<input name="reference" required></label> '
                "<label>Payment method (name it as you pay) "
                '<input name="method" required></label> '
                '<label>Created by <input name="created_by" required></label>',
                "Create payout batch from this statement",
            )
        )
        body = f"""
        <p>Period {esc(statement["period_start"])} to
        {esc(statement["period_end"])}, currency
        {esc(statement["currency"])}, pay rounded half-up to
        {statement["decimal_places"]} decimal places per line;
        the total is the sum of the rounded lines.
        <a href="/wages/{statement_id}.csv">Accountant statement (CSV)</a>
        <a href="/wages/{statement_id}/print">Printable statement</a></p>
        <table><tr><th>Labeler</th><th>Hours</th><th>Hourly rate</th>
        <th>Pay ({esc(statement["currency"])})</th><th>Standing</th>
        <th>Correct</th></tr>{rows}
        <tr><th>Total</th><th>{statement["total_hours"]}</th><th></th>
        <th>{statement["total_pay"]}</th><th></th><th></th></tr></table>
        {_median_rate_note(statement)}
        {_copied_note(statement)}
        {cancelled_note}
        {_missing_note(self.store.wage_statement_missing_labelers(statement_id))}
        {history_block}
        <h2>Payout batch</h2>
        {payout_block}
        <h2>Add a labeler's hours</h2>
        {
            self.form(
                f"/wages/{statement_id}/entries",
                f'<label>Labeler <select name="labeler_id">{options}</select>'
                "</label> "
                '<label>Hours <input name="hours" required></label> '
                "<label>Hourly rate (your rate; 0 only if you mean it) "
                '<input name="hourly_rate" required></label> '
                '<label>Recorded by <input name="recorded_by" required></label> '
                '<label><input type="checkbox" '
                'name="confirm_duplicate_period" value="1"> This labeler '
                "already has hours in another statement for this period "
                "and this second statement is right</label> "
                "<label>Why a second statement "
                '<input name="duplicate_period_reason"></label>',
                "Add entry",
            )
        }
        {standing_block}
        """
        return self.page(f"Pay statement #{statement_id}", body, message, error)

    def wage_statement_print_page(self, statement_id: int) -> bytes | None:
        """The statement as a clean printed page: active lines and
        the same totals the screen and the CSV show, no editing
        controls or navigation. A cancelled statement refuses,
        exactly like the export, so it cannot be printed as
        payable; restore it first."""
        statement = self.store.get_wage_statement(statement_id)
        if statement is None:
            return None
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement_id} is cancelled "
                f"({statement['cancel_reason']}); restore it before "
                "printing"
            )
        rows = "".join(
            f"<tr><td>{esc(entry['labeler_name'])}</td>"
            f"<td>{entry['hours']}</td>"
            f"<td>{entry['hourly_rate']}</td>"
            f"<td>{entry['pay']}</td></tr>"
            for entry in statement["entries"]
            if not entry["cancelled_at"]
        )
        if not rows:
            rows = '<tr><td colspan="4">No entries.</td></tr>'
        cancelled_note = _cancelled_note(statement, "the lines and the total")
        body = (
            print_head(f"Pay statement #{statement_id}", "52rem")
            + f"""<p class="no-print"><a href="/wages/{statement_id}">Back to the
statement screen</a> <a href="/wages/{statement_id}.csv">Accountant
statement (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Pay statement #{statement_id}</h1>
<p>Period {esc(statement["period_start"])} to
{esc(statement["period_end"])}, currency
{esc(statement["currency"])}, pay rounded half-up to
{statement["decimal_places"]} decimal places per line; the total
is the sum of the rounded lines. Created by
{esc(statement["created_by"])}.</p>
<table><tr><th>Labeler</th><th>Hours</th><th>Hourly rate</th>
<th>Pay ({esc(statement["currency"])})</th></tr>{rows}
<tr><th>Total</th><th>{statement["total_hours"]}</th><th></th>
<th>{statement["total_pay"]}</th></tr></table>
{_median_rate_note(statement)}
{_copied_note(statement)}
{cancelled_note}
{_missing_note(self.store.wage_statement_missing_labelers(statement_id))}
"""
            + print_sign_footer("Prepared by / date", "Received by / date")
        )
        return body.encode()
