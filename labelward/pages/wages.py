"""Wages screen: hours and pay per labeler, accountant statement."""

import io
from decimal import Decimal

from ..csv_writer import csv_writer
from ..store_common import _csv_cell
from ..store_payout import PayoutBatchRow
from ..store_wages import exact_quantize, exact_sum
from ..wages_sheet import (
    WageListRow,
    wage_currency_totals,
    wage_list_csv,
    wage_list_rows,
)
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .wages_statement import WagesStatementPagesMixin
from .wages_statement import WagesStore as WagesStore


class WagesPagesMixin(WagesStatementPagesMixin, PagesShellContract):
    @staticmethod
    def _currency_totals_block(rows: list[WageListRow]) -> str:
        """Active totals per declared currency with the median
        statement pay and median statement hours: the middle
        active statement total and hours in that currency (the
        mean of the two middle values for an even count),
        after the NIST/SEMATECH e-Handbook of Statistical
        Methods, 1.3.5.1 Measures of Location. Cancelled
        statements stay outside, a currency with no active
        statement has no median, and no exchange rate or
        typical-pay or typical-hours target is invented."""
        totals = "".join(
            f"<tr><td>{esc(t['currency'])}</td><td>{t['statements']}</td>"
            f"<td>{t['total_hours']}</td><td>{t['total_pay']}</td>"
            f"<td>{t['median_statement_pay']}</td>"
            f"<td>{t['median_statement_hours']}</td></tr>"
            for t in wage_currency_totals(rows)
        )
        if not totals:
            return ""
        return (
            "<h2>Active totals per currency</h2>"
            "<p>Median statement pay and median statement hours are "
            "the middle active statement total and hours in each "
            "currency (the mean of the two middle values for an "
            "even count); cancelled statements stay outside "
            "them.</p>"
            "<table><tr><th>Currency</th><th>Active statements</th>"
            "<th>Total hours</th><th>Total pay</th>"
            "<th>Median statement pay</th>"
            f"<th>Median statement hours</th></tr>{totals}</table>"
        )

    def wages_page(self, message: str | None = None, error: str | None = None) -> bytes:
        rows = ""
        for statement in self.store.list_wage_statements():
            standing = (
                f"cancelled: {esc(statement['cancel_reason'])}"
                if statement["cancelled_at"]
                else "active"
            )
            rows += (
                f'<tr><td><a href="/wages/{statement["id"]}">'
                f"Statement #{statement['id']}</a></td>"
                f"<td>{esc(statement['period_start'])} to "
                f"{esc(statement['period_end'])}</td>"
                f"<td>{esc(statement['currency'])}</td>"
                f"<td>{statement['total_hours']}</td>"
                f"<td>{statement['total_pay']}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="6">No pay statements yet.</td></tr>'
        body = f"""
        <p><a href="/wages/print">Printable pay statements</a>
        <a href="/wages.csv">Download CSV</a>
        <a href="/wages/decisions/print">Printable wage statement
        decisions</a>
        (<a href="/wages/decisions.csv">Decisions CSV</a>)
        <a href="/wages/entry-decisions/print">Printable wage entry
        decisions</a>
        (<a href="/wages/entry-decisions.csv">Entry decisions
        CSV</a>)</p>
        <p>Record each labeler's hours and hourly rate for a pay
        period you declare. The period, the currency name, and the
        decimal places are yours to type — nothing is preselected.
        Pay per line is hours x rate, rounded half-up to the declared
        places; the total is the sum of the rounded lines.</p>
        <table><tr><th>Statement</th><th>Period</th><th>Currency</th>
        <th>Total hours</th><th>Total pay</th><th>Standing</th></tr>
        {rows}</table>
        {self._currency_totals_block(wage_list_rows(self.store.list_wage_statements()))}
        <h2>New pay statement</h2>
        {
            self.form(
                "/wages",
                "<label>Period start (YYYY-MM-DD) "
                '<input name="period_start" type="date" required></label> '
                "<label>Period end (YYYY-MM-DD) "
                '<input name="period_end" type="date" required></label> '
                "<label>Currency (name it as you pay it) "
                '<input name="currency" required></label> '
                "<label>Decimal places pay is rounded to "
                '<input name="decimal_places" required></label> '
                '<label>Created by <input name="created_by" required></label>',
                "Create statement",
            )
        }
        """
        return self.page("Hours and pay", body, message, error)

    def wages_csv(self) -> bytes:
        """The statements list as CSV: same rows as screen and print."""
        return wage_list_csv(wage_list_rows(self.store.list_wage_statements()))

    def wages_print_page(self) -> bytes:
        """The statements list as a clean printed sheet: the same
        statements the Hours and pay screen shows, no form. A
        cancelled statement stays named with its reason and is
        outside the active totals, which are summed per declared
        currency with no invented exchange rate."""
        rows = wage_list_rows(self.store.list_wage_statements())
        active = sum(1 for r in rows if r["standing"] == "active")
        body_rows = (
            "".join(
                f"<tr><td>Statement #{r['statement']}</td>"
                f"<td>{esc(r['period_start'])} to {esc(r['period_end'])}</td>"
                f"<td>{esc(r['currency'])}</td>"
                f"<td>{r['total_hours']}</td><td>{r['total_pay']}</td>"
                f"<td>{esc(r['standing'])}</td></tr>"
                for r in rows
            )
            or '<tr><td colspan="6">No pay statements yet.</td></tr>'
        )
        totals_block = self._currency_totals_block(rows)
        body = (
            print_head("Printable pay statements", "56rem")
            + f"""<p class="no-print"><a href="/wages">Back to hours and pay</a>
<a href="/wages.csv">Download CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable pay statements</h1>
<p>Statements {len(rows)}. Active {active}.
Cancelled {len(rows) - active} (named below, outside the active
totals). Active totals are summed per currency as declared; no
exchange rate is invented.</p>
<table><tr><th>Statement</th><th>Period</th><th>Currency</th>
<th>Total hours</th><th>Total pay</th><th>Standing</th></tr>
{body_rows}</table>
{totals_block}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def _payout_list(self, statement_id: int) -> list[PayoutBatchRow] | None:
        if self.store.get_wage_statement(statement_id) is None:
            return None
        return self.store.list_payout_batches(statement_id)

    @staticmethod
    def _payout_standing(batch: PayoutBatchRow) -> str:
        standing = (
            f"cancelled: {batch['cancel_reason']}"
            if batch["cancelled_at"]
            else "standing"
        )
        if batch["statement_cancel_reason"]:
            standing += f"; statement cancelled: {batch['statement_cancel_reason']}"
        for line in batch["lines"]:
            if line["status"] == "deducted":
                standing += (
                    f"; deduction {line['labeler_name']} {line['amount']} "
                    f"{batch['currency']} overpaid on statement "
                    f"#{line['deduction_statement_id']}, "
                    f"dated {line['deduction_date']}"
                )
        return standing

    def payout_batches_print_page(self, statement_id: int) -> bytes | None:
        """The statement's payout batches as a clean printed list:
        the same rows the statement screen lists, cancelled batches
        named with their reason and outside the standing totals."""
        statement = self.store.get_wage_statement(statement_id)
        if statement is None:
            return None
        batches = self.store.list_payout_batches(statement_id)
        standing = [b for b in batches if not b["cancelled_at"]]
        places = statement["decimal_places"]
        totals = {
            key: format(
                exact_quantize(exact_sum(Decimal(b[key]) for b in standing), places),
                "f",
            )
            for key in ("total", "paid_total", "remaining")
        }
        rows = "".join(
            f"<tr><td>{esc(b['reference'])}</td>"
            f"<td>{esc(b['method'])}</td>"
            f"<td>{esc(b['currency'])}</td>"
            f"<td>{b['total']}</td><td>{b['paid_total']}</td>"
            f"<td>{b['remaining']}</td>"
            "<td>"
            + esc(b["paid_percent"] + "%" if b["paid_percent"] else "undefined")
            + "</td>"
            f"<td>{esc(self._payout_standing(b))}</td></tr>"
            for b in batches
        )
        if not rows:
            rows = '<tr><td colspan="8">No payout batches yet.</td></tr>'
        cancelled_note = (
            f"<p>This statement is cancelled: "
            f"{esc(statement['cancel_reason'])} "
            f"(by {esc(statement['cancelled_by'])}).</p>"
            if statement["cancelled_at"]
            else ""
        )
        body = (
            print_head(f"Printable payout batches — statement #{statement_id}", "52rem")
            + f"""<p class="no-print"><a href="/wages/{statement_id}">Back to the
statement screen</a> <a href="/wages/{statement_id}/payouts.csv">Payout
batches (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Printable payout batches</h1>
<p>Pay statement #{statement_id}, period
{esc(statement["period_start"])} to {esc(statement["period_end"])},
currency {esc(statement["currency"])}. Batches {len(batches)} ·
Standing {len(standing)} · Cancelled {len(batches) - len(standing)}.
Standing totals: total {totals["total"]}, paid
{totals["paid_total"]}, remaining {totals["remaining"]}
{esc(statement["currency"])}; a cancelled batch is named with its
reason and stays outside the standing totals.</p>
{cancelled_note}
<table><tr><th>Reference</th><th>Method</th><th>Currency</th>
<th>Total</th><th>Paid</th><th>Remaining</th><th>Paid percent</th>
<th>Standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def payout_batches_csv(self, statement_id: int) -> bytes | None:
        """One CSV row per payout batch of the statement, the same
        rows the screen and the printed list show."""
        batches = self._payout_list(statement_id)
        if batches is None:
            return None
        out = io.StringIO()
        writer = csv_writer(out, lineterminator="\n")
        writer.writerow(
            [
                "reference",
                "method",
                "currency",
                "total",
                "paid",
                "remaining",
                "paid_percent",
                "standing",
            ]
        )
        for b in batches:
            writer.writerow(
                [
                    _csv_cell(b["reference"]),
                    _csv_cell(b["method"]),
                    _csv_cell(b["currency"]),
                    b["total"],
                    b["paid_total"],
                    b["remaining"],
                    f"{b['paid_percent']}%" if b["paid_percent"] else "undefined",
                    _csv_cell(self._payout_standing(b)),
                ]
            )
        return out.getvalue().encode()
