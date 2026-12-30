"""Delivery checklist screen: declared items, ready only all done."""

from typing import TYPE_CHECKING, Protocol

from ..delivery_checklist import ChecklistReport
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    archived_print_note,
    register_row_actions,
)


class ChecklistStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def delivery_checklist(self, batch_id: int) -> ChecklistReport: ...


def _fields(
    item: str = "",
    owner: str = "",
    due: str = "",
    done_date: str = "",
    done_by: str = "",
) -> str:
    return (
        f'<label>Item <input name="item" value="{esc(item)}" required></label> '
        f'<label>Owner <input name="owner" value="{esc(owner)}" required></label> '
        "<label>Due date (YYYY-MM-DD) "
        f'<input name="due_date" value="{esc(due)}" required></label> '
        '<label>State <select name="state" required>'
        '<option value="">choose done or missing</option>'
        '<option value="done">done</option>'
        '<option value="missing">missing</option></select></label> '
        "<label>Done date (done only) "
        f'<input name="done_date" value="{esc(done_date)}"></label> '
        "<label>Done by (done only) "
        f'<input name="done_by" value="{esc(done_by)}"></label> '
    )


class DeliveryChecklistPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> ChecklistStore: ...

    def delivery_checklist_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.delivery_checklist(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median = report["median_done_vs_due_days"]
        median_text = "undefined" if median is None else f"{format(median, 'f')} days"
        verdict = "ready to deliver" if report["ready"] else "not ready to deliver"
        missing = ", ".join(report["missing_items"]) or "none"
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/delivery-checklist/{row['id']}"
            actions, standing = register_row_actions(
                self.form,
                base,
                row["withdrawn"],
                _fields(
                    row["item"],
                    row["owner"],
                    row["due_date"],
                    row["done_date"] or "",
                    row["done_by"] or "",
                ),
            )
            rows += (
                f"<tr><td>{esc(row['item'])}</td><td>{esc(row['owner'])}</td>"
                f"<td>{esc(row['due_date'])}</td><td>{esc(row['state'])}</td>"
                f"<td>{esc(row['done_date'] or '')}</td>"
                f"<td>{esc(row['done_by'] or '')}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="8">No checklist items declared yet. '
                "Declare the items this delivery needs; no list is "
                "imposed.</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>You declare each delivery item, its owner, and its due
        date, and say plainly whether it is done or missing —
        nothing is preselected and no checklist is imposed. This
        batch is <strong>{verdict}</strong>: ready only when at
        least one standing item is declared and every standing
        item is done. Standing {report["standing"]}, done
        {report["done"]}, missing {report["missing"]},
withdrawn
        {report["withdrawn"]} named beside the total; done share
        {percent_text}; median done-versus-due {median_text}
        (done date minus the due date you declared, negative is
        early; NIST/SEMATECH e-Handbook 1.3.5.1). Missing now:
        {esc(missing)}.</p>
        <p><a href="/batch/{batch_id}/delivery-checklist.csv">Download
        this checklist as CSV</a>, or open the
        <a href="/batch/{batch_id}/delivery-checklist/print">Printable
        delivery checklist</a> sheet, or the
        <a href="/delivery-checklist/decisions/print">Printable
        delivery checklist decisions</a> register
        (<a href="/delivery-checklist/decisions.csv">CSV</a>).</p>
        <table><tr><th>Item</th><th>Owner</th><th>Due</th><th>State</th>
        <th>Done date</th><th>Done by</th><th>Standing</th>
        <th>Correct / withdraw / restore</th></tr>{rows}</table>
        <h2>Declare an item</h2>
        {
            self.form(
                f"/batch/{batch_id}/delivery-checklist",
                _fields() + '<label>Recorded by <input name="actor" required></label>',
                "Declare item",
            )
        }
        """
        return self.page(f"Delivery checklist — {batch['name']}", body, message, error)

    def delivery_checklist_print_page(self, batch_id: int) -> bytes | None:
        """The checklist as a clean printed sheet: the same report
        as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.delivery_checklist(batch_id)
        percent = report["percent_done"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median = report["median_done_vs_due_days"]
        median_text = "undefined" if median is None else f"{format(median, 'f')} days"
        verdict = "ready to deliver" if report["ready"] else "not ready to deliver"
        missing = ", ".join(report["missing_items"]) or "none"
        archived = archived_print_note(batch["archived_at"])
        rows = ""
        for row in report["rows"]:
            standing = "withdrawn" if row["withdrawn"] else "standing"
            rows += (
                f"<tr><td>{esc(row['item'])}</td><td>{esc(row['owner'])}</td>"
                f"<td>{esc(row['due_date'])}</td><td>{esc(row['state'])}</td>"
                f"<td>{esc(row['done_date'] or '')}</td>"
                f"<td>{esc(row['done_by'] or '')}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="7">No checklist items declared yet. '
                "Declare the items this delivery needs; no list is "
                "imposed.</td></tr>"
            )
        body = (
            print_head(f"Delivery checklist: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/delivery-checklist">
Back to delivery checklist</a>
<a href="/batch/{batch_id}/delivery-checklist.csv">
Download this checklist as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Delivery checklist</h1>
<p>Batch {esc(batch["name"])}.{archived} The items the leader
declared this delivery needs, each plainly done or missing —
nothing is preselected and no checklist is imposed. This batch
is <strong>{verdict}</strong>: ready only when at least one
standing item is declared and every standing item is done.
Standing {report["standing"]}, done {report["done"]},
missing {report["missing"]}, withdrawn {report["withdrawn"]} named
beside the total; done share {percent_text};
median done-versus-due {median_text} (done date minus the due date
you declared, negative is early; NIST/SEMATECH e-Handbook
1.3.5.1). Missing now: {esc(missing)}.</p>
<table><tr><th>Item</th><th>Owner</th><th>Due</th><th>State</th>
<th>Done date</th><th>Done by</th><th>Standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
