"""Shift handover screen: open items for the next shift."""

import io
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..store_common import _csv_cell
from ..store_handover import HandoverRow
from .common import PagesShellContract, esc
from .handover_medians import (
    median_done_percent as median_done_percent,
)
from .handover_medians import (
    median_handovers_per_creator as median_handovers_per_creator,
)
from .handover_medians import (
    median_items_per_handover as median_items_per_handover,
)
from .print_style import PRINT_SIGN_FOOTER, print_head, print_sign_footer
from .register_common import register_reason_form


class HandoverStore(Protocol):
    """The store surface the handover pages use."""

    def list_handovers(self) -> list[HandoverRow]: ...

    def get_handover(self, handover_id: int) -> HandoverRow | None: ...


class HandoverPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> HandoverStore: ...

    def handover_page(
        self, message: str | None = None, error: str | None = None
    ) -> bytes:
        handovers = self.store.list_handovers()
        median = median_done_percent(handovers)
        median_text = (
            f"Median done percent {median}% across the standing "
            "handovers with standing items, each handover weighing "
            "equally (middle value; NIST/SEMATECH e-Handbook "
            "1.3.5.1); withdrawn handovers and handovers with no "
            "standing items stay outside it."
            if median is not None
            else "Median done percent undefined (no standing "
            "handover with standing items)."
        )
        items_median = median_items_per_handover(handovers)
        median_text += (
            f" Median items per standing handover {items_median} "
            "(the middle open-plus-done count, each standing "
            "handover weighing equally, including one with no "
            "items at a true 0; NIST/SEMATECH e-Handbook 1.3.5.1); "
            "withdrawn handovers stay outside it."
            if items_median is not None
            else " Median items per standing handover undefined (no standing handover)."
        )
        creator_median = median_handovers_per_creator(handovers)
        median_text += (
            f" Median handovers per creator {creator_median} "
            "(the middle standing-handover count per named "
            "creator, each named creator weighing equally; "
            "NIST/SEMATECH e-Handbook 1.3.5.1); withdrawn "
            "handovers stay outside it, and a creator with no "
            "standing handover is not invented as a zero."
            if creator_median is not None
            else " Median handovers per creator undefined (no "
            "standing handover with a named creator)."
        )
        rows = ""
        for handover in handovers:
            standing = (
                f"withdrawn: {esc(handover['withdraw_reason'])}"
                if handover["withdrawn_at"]
                else "standing"
            )
            ack = (
                f"acknowledged by {esc(handover['acknowledged_by'])}"
                if handover["acknowledged_by"]
                else "not acknowledged yet"
            )
            percent = (
                f"{handover['done_percent']}% done"
                if handover["done_percent"] is not None
                else "done percent undefined (no standing items)"
            )
            rows += (
                f'<tr><td><a href="/handover/{handover["id"]}">'
                f"{esc(handover['shift_label'])}</a></td>"
                f"<td>{esc(handover['from_name'])} to "
                f"{esc(handover['to_name'])}</td>"
                f"<td>{handover['open_count']} open, "
                f"{handover['done_count']} done, {percent}</td>"
                f"<td>{ack}</td><td>{standing}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="5">No shift handovers yet.</td></tr>'
        body = f"""
        <p>Hand the open items to the next shift in writing: the
        shift, who hands over to whom, a note, and each open item
        with a named owner. The incoming shift acknowledges the
        handover and closes items as they finish.
        <a href="/handover.csv">Handovers CSV</a>, or open the
        <a href="/handover/print">Printable shift handovers
        sheet</a>, or the
        <a href="/handover/open-items/print">Printable open handover
        items</a> register
        (<a href="/handover/open-items.csv">Open items CSV</a>), or
        the <a href="/handover/decisions/print">Printable handover
        decisions</a> register
        (<a href="/handover/decisions.csv">Handover decisions
        CSV</a>). {median_text}</p>
        <table><tr><th>Shift</th><th>Handover</th><th>Items</th>
        <th>Acknowledgement</th><th>Standing</th></tr>{rows}</table>
        <h2>New shift handover</h2>
        {
            self.form(
                "/handover",
                '<label>Shift <input name="shift_label" required></label> '
                '<label>From <input name="from_name" required></label> '
                '<label>To <input name="to_name" required></label> '
                '<label>Note <input name="note" required></label> '
                '<label>Written by <input name="created_by" required></label>',
                "Create handover",
            )
        }
        """
        return self.page("Shift handover", body, message, error)

    def handover_detail_page(
        self,
        handover_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        handover = self.store.get_handover(handover_id)
        if handover is None:
            return None
        item_rows = ""
        for item in handover["items"]:
            if item["withdrawn_at"]:
                state = f"withdrawn: {esc(item['withdraw_reason'])}"
                actions = register_reason_form(
                    self.form,
                    f"/handover/{handover_id}/items/{item['id']}/restore",
                    "restore",
                    "Restore item",
                )
            elif item["done_by"]:
                state = f"done by {esc(item['done_by'])}"
                actions = self.form(
                    f"/handover/{handover_id}/items/{item['id']}/reopen",
                    '<label>Why reopen <input name="reason" required></label> '
                    '<label>Recorded by <input name="actor" required></label>',
                    "Reopen item",
                )
            else:
                state = "open"
                if item["reopened_reason"]:
                    state += f" (reopened: {esc(item['reopened_reason'])})"
                actions = self.form(
                    f"/handover/{handover_id}/items/{item['id']}/close",
                    '<label>Closed by <input name="actor" required></label>',
                    "Close item",
                ) + register_reason_form(
                    self.form,
                    f"/handover/{handover_id}/items/{item['id']}/withdraw",
                    "withdraw",
                    "Withdraw item",
                )
            item_rows += (
                f"<tr><td>{esc(item['item_text'])}</td>"
                f"<td>{esc(item['owner'])}</td><td>{state}</td>"
                f"<td>{actions}</td></tr>"
            )
        if not item_rows:
            item_rows = '<tr><td colspan="4">No open items yet.</td></tr>'
        percent = (
            f"{handover['done_percent']}% done"
            if handover["done_percent"] is not None
            else "done percent undefined (no standing items)"
        )
        if handover["acknowledged_by"]:
            ack = (
                f"<p>acknowledged by {esc(handover['acknowledged_by'])} "
                f"at {esc(handover['acknowledged_at'])}</p>"
            )
        else:
            ack = self.form(
                f"/handover/{handover_id}/acknowledge",
                '<label>Acknowledged by <input name="actor" required></label>',
                "Acknowledge handover",
            )
        if handover["withdrawn_at"]:
            standing_note = (
                f"<p class='warn'>Withdrawn: "
                f"{esc(handover['withdraw_reason'])} — items cannot "
                "change until it is restored.</p>"
            )
            handover_actions = register_reason_form(
                self.form,
                f"/handover/{handover_id}/restore",
                "restore",
                "Restore handover",
            )
        else:
            standing_note = ""
            handover_actions = register_reason_form(
                self.form,
                f"/handover/{handover_id}/withdraw",
                "withdraw",
                "Withdraw handover",
            )
        body = f"""
        <p>{esc(handover["from_name"])} to {esc(handover["to_name"])}:
        {esc(handover["note"])} Written by
        {esc(handover["created_by"])}.
        {handover["open_count"]} open, {handover["done_count"]} done,
        {percent}. <a href="/handover/{handover_id}.csv">Items CSV</a>,
        or open the <a href="/handover/{handover_id}/print">Printable
        shift handover sheet</a>.</p>
        {standing_note}{ack}
        <h2>Open items</h2>
        <table><tr><th>Item</th><th>Owner</th><th>State</th><th></th></tr>
        {item_rows}</table>
        <h2>Add an open item</h2>
        {
            self.form(
                f"/handover/{handover_id}/items",
                '<label>Item <input name="item_text" required></label> '
                '<label>Owner <input name="owner" required></label> '
                '<label>Written by <input name="created_by" required></label>',
                "Add item",
            )
        }
        {handover_actions}
        """
        return self.page(handover["shift_label"], body, message, error)

    def handover_print_page(self, handover_id: int) -> bytes | None:
        """The shift handover as a clean printed sheet: the same
        record as the detail screen and Items CSV, no form or
        navigation. Withdrawn handovers and items are named with
        their reason and stay outside the counts; the done percent
        is undefined when no standing items remain."""
        handover = self.store.get_handover(handover_id)
        if handover is None:
            return None
        withdrawn = sum(1 for item in handover["items"] if item["withdrawn_at"])
        percent = handover["done_percent"]
        percent_text = "undefined" if percent is None else f"{percent}%"
        if handover["acknowledged_by"]:
            ack = (
                f"acknowledged by {esc(handover['acknowledged_by'])} "
                f"at {esc(handover['acknowledged_at'])}"
            )
        else:
            ack = "not acknowledged yet"
        standing = (
            f"Withdrawn: {esc(handover['withdraw_reason'])}"
            if handover["withdrawn_at"]
            else "standing"
        )
        rows = ""
        for item in handover["items"]:
            if item["withdrawn_at"]:
                state = f"withdrawn: {esc(item['withdraw_reason'])}"
            elif item["done_by"]:
                state = f"done by {esc(item['done_by'])}"
            else:
                state = "open"
                if item["reopened_reason"]:
                    state += f" (reopened: {esc(item['reopened_reason'])})"
            rows += (
                f"<tr><td>{esc(item['item_text'])}</td>"
                f"<td>{esc(item['owner'])}</td><td>{state}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="3">No open items yet.</td></tr>'
        body = (
            print_head("Shift handover sheet", "56rem")
            + f"""<p class="no-print"><a href="/handover/{handover_id}">Back to shift
handover</a> <a href="/handover/{handover_id}.csv">Items CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Shift handover sheet</h1>
<p>{esc(handover["shift_label"])}: {esc(handover["from_name"])} to
{esc(handover["to_name"])}. {esc(handover["note"])} Written by
{esc(handover["created_by"])}. {ack}. {standing}. Withdrawn items
are named and stay outside the counts.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Open</td><td>{handover["open_count"]}</td></tr>
<tr><td>Done</td><td>{handover["done_count"]}</td></tr>
<tr><td>Withdrawn (named, outside the counts)</td>
<td>{withdrawn}</td></tr>
<tr><td>Done share</td><td>{percent_text}</td></tr>
</table>
<h2>Open items</h2>
<table><tr><th>Item</th><th>Owner</th><th>State</th></tr>{rows}</table>
"""
            + print_sign_footer("Handed over by / date", "Received by / date")
        )
        return body.encode()

    def handovers_csv(self) -> bytes:
        """The handovers list as CSV: same rows as screen and sheet,
        with the median items per standing handover, the median
        done percent of the standing handovers and the median
        standing handovers per named creator on every row."""
        handovers = self.store.list_handovers()
        median = median_done_percent(handovers) or "undefined"
        items_median = median_items_per_handover(handovers) or "undefined"
        creator_median = median_handovers_per_creator(handovers) or "undefined"
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "shift",
                "from",
                "to",
                "state",
                "acknowledged_by",
                "open_items",
                "done_items",
                "done_percent",
                "detail",
                "median_items_per_handover",
                "median_done_percent",
                "median_handovers_per_creator",
            ]
        )
        for handover in handovers:
            withdrawn = bool(handover["withdrawn_at"])
            writer.writerow(
                [
                    _csv_cell(handover["shift_label"]),
                    _csv_cell(handover["from_name"]),
                    _csv_cell(handover["to_name"]),
                    "withdrawn" if withdrawn else "standing",
                    _csv_cell(handover["acknowledged_by"] or ""),
                    handover["open_count"],
                    handover["done_count"],
                    handover["done_percent"] or "undefined",
                    _csv_cell(
                        f"withdrawn: {handover['withdraw_reason']}" if withdrawn else ""
                    ),
                    items_median,
                    median,
                    creator_median,
                ]
            )
        return out.getvalue().encode()

    def handovers_print_page(self) -> bytes:
        """The handovers list as a clean printed sheet: the same
        rows as the screen and CSV, no form or navigation. Totals
        count standing handovers only; withdrawn ones are named
        with their reason outside the totals, and a handover with
        no standing items shows its percent undefined."""
        handovers = self.store.list_handovers()
        standing = [h for h in handovers if not h["withdrawn_at"]]
        withdrawn = len(handovers) - len(standing)
        acknowledged = sum(1 for h in standing if h["acknowledged_by"])
        open_items = sum(h["open_count"] for h in standing)
        done_items = sum(h["done_count"] for h in standing)
        median = median_done_percent(handovers)
        median_text = "undefined" if median is None else f"{median}%"
        items_median = median_items_per_handover(handovers)
        items_median_text = "undefined" if items_median is None else items_median
        creator_median = median_handovers_per_creator(handovers)
        creator_median_text = "undefined" if creator_median is None else creator_median
        rows = ""
        for handover in handovers:
            state = (
                f"withdrawn: {esc(handover['withdraw_reason'])}"
                if handover["withdrawn_at"]
                else "standing"
            )
            ack = (
                f"acknowledged by {esc(handover['acknowledged_by'])}"
                if handover["acknowledged_by"]
                else "not acknowledged yet"
            )
            percent = (
                f"{handover['done_percent']}% done"
                if handover["done_percent"] is not None
                else "done percent undefined (no standing items)"
            )
            rows += (
                f"<tr><td>{esc(handover['shift_label'])}</td>"
                f"<td>{esc(handover['from_name'])} to "
                f"{esc(handover['to_name'])}</td>"
                f"<td>{handover['open_count']} open, "
                f"{handover['done_count']} done, {percent}</td>"
                f"<td>{ack}</td><td>{state}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="5">No shift handovers yet.</td></tr>'
        body = (
            print_head("Printable shift handovers", "56rem")
            + f"""<p class="no-print"><a href="/handover">Back to shift handover</a>
<a href="/handover.csv">Handovers CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable shift handovers</h1>
<p>Every shift handover as recorded. Totals count standing
handovers only; withdrawn handovers are named with their reason
outside the totals.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Handovers {len(handovers)}</td><td>Standing {len(standing)}</td></tr>
<tr><td>Withdrawn {withdrawn}</td>
<td>Acknowledged {acknowledged}</td></tr>
<tr><td>Open items {open_items}</td><td>Done items {done_items}</td></tr>
<tr><td>Median done percent</td><td>{median_text}</td></tr>
<tr><td>Median items per standing handover</td>
<td>{items_median_text}</td></tr>
<tr><td>Median handovers per creator</td>
<td>{creator_median_text}</td></tr>
</table>
<p>Median done percent is the middle done share of the standing
handovers with standing items, each handover weighing equally
(mean of the two middle values for an even count; NIST/SEMATECH
e-Handbook 1.3.5.1); withdrawn handovers and handovers with no
standing items stay outside it, and it is undefined when none
remain. Median items per standing handover is the middle
open-plus-done count of the standing handovers, each weighing
equally including one with no items at a true 0; withdrawn
handovers stay outside it, and it is undefined when no standing
handover remains. Median handovers per creator is the middle
standing-handover count per named creator, each named creator
weighing equally (mean of the two middle values for an even
count; NIST/SEMATECH e-Handbook 1.3.5.1); withdrawn handovers
stay outside it, a creator with no standing handover is not
invented as a zero, and it is undefined when no named creator
remains.</p>
<h2>Handovers</h2>
<table><tr><th>Shift</th><th>Handover</th><th>Items</th>
<th>Acknowledgement</th><th>Standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
