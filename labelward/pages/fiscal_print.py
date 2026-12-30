"""Printable fiscal-year setting sheet and CSV (Periods screen).

Both read the same recorded period_settings row the Periods screen
saves, so the paper setting cannot disagree with the calendar
periods are cut by. Only the current setting is kept; earlier
settings are not recorded, and the sheet names that instead of
inventing a history. Not set is named, never a default month: no
external source sets the fiscal calendar.
"""

import calendar
import io
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..store_common import _csv_cell
from ..store_periods_split import FiscalSettingRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class FiscalPrintStore(Protocol):
    def fiscal_setting(self) -> FiscalSettingRow | None: ...


class FiscalPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> FiscalPrintStore: ...

    def fiscal_print_page(self) -> bytes:
        """The recorded fiscal-year setting as a clean printed
        sheet: current month, who set it, when, and why, no form."""
        setting = self.store.fiscal_setting()
        if setting is None:
            standing = (
                "<p>Standing: not set — no fiscal calendar is assumed, "
                "and no month is chosen for you. Name the fiscal-year "
                "start on the Periods screen first.</p>"
            )
            rows = (
                '<tr><td>not set</td><td colspan="5">No fiscal-year '
                "start recorded.</td></tr>"
            )
        else:
            month = setting["fiscal_start_month"]
            standing = (
                f"<p>Standing: current — the fiscal year starts in "
                f"{month} {esc(calendar.month_name[month])}, as named "
                f"by {esc(setting['set_by'])}. Quarters are the "
                "3-month blocks from that month.</p>"
            )
            rows = (
                f"<tr><td>current</td><td>{month}</td>"
                f"<td>{esc(calendar.month_name[month])}</td>"
                f'<td dir="auto">{esc(setting["set_by"])}</td>'
                f"<td>{esc(setting['set_at'])}</td>"
                f'<td dir="auto">'
                f"{esc(setting['change_reason'] or 'none recorded')}"
                "</td></tr>"
            )
        body = (
            print_head("Printable fiscal-year setting", "56rem")
            + f"""<p class="no-print"><a href="/periods">Back to periods</a>
<a href="/periods/fiscal.csv">Download fiscal-year setting as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable fiscal-year setting</h1>
{standing}
<p>Only the current setting is kept: changing the start replaces
this row, earlier settings are not recorded, and issued periods
keep the calendar they were issued under. Printing this sheet
records and changes nothing.</p>
<table><tr><th>Standing</th><th>Fiscal start month</th>
<th>Month</th><th>Set by</th><th>Set at</th>
<th>Change reason</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def fiscal_csv(self) -> str:
        """One row for the recorded setting, same row as the sheet;
        not set is one named row, never a default month."""
        setting = self.store.fiscal_setting()
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "standing",
                "fiscal_start_month",
                "month_name",
                "set_by",
                "set_at",
                "change_reason",
            ]
        )
        if setting is None:
            writer.writerow(["not set", "", "", "", "", ""])
        else:
            month = setting["fiscal_start_month"]
            writer.writerow(
                [
                    "current",
                    month,
                    calendar.month_name[month],
                    _csv_cell(setting["set_by"]),
                    setting["set_at"],
                    _csv_cell(setting["change_reason"] or ""),
                ]
            )
        return out.getvalue()
