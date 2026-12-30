"""Item questions screen: labeler questions/flags, leader answers."""

from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_item_notes import ItemNotesReport
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import register_reason_form


class ItemNotesStore(Protocol):
    """The store surface the item-notes page uses."""

    def item_notes(self, batch_id: int | None = None) -> ItemNotesReport: ...

    def list_batches(self) -> list[BatchRow]: ...


class ItemNotesPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> ItemNotesStore: ...

    def item_notes_page(
        self, message: str | None = None, error: str | None = None
    ) -> bytes:
        report = self.store.item_notes()
        rows = ""
        for note in report["notes"]:
            if note["withdrawn_at"]:
                state = f"withdrawn: {esc(note['withdraw_reason'])}"
                actions = register_reason_form(
                    self.form,
                    f"/item-notes/{note['id']}/restore",
                    "restore",
                    "Restore note",
                )
            elif note["answer_text"]:
                state = (
                    f"answered by {esc(note['answered_by'])}: "
                    f"{esc(note['answer_text'])}"
                )
                actions = self.form(
                    f"/item-notes/{note['id']}/reopen",
                    '<label>Why reopen <input name="reason" required></label> '
                    '<label>Recorded by <input name="actor" required></label>',
                    "Reopen note",
                )
            else:
                state = "open"
                if note["reopened_reason"]:
                    state += f" (reopened: {esc(note['reopened_reason'])})"
                actions = self.form(
                    f"/item-notes/{note['id']}/answer",
                    '<label>Answer <input name="answer" required></label> '
                    '<label>Answered by <input name="answered_by" required></label>',
                    "Answer",
                ) + register_reason_form(
                    self.form,
                    f"/item-notes/{note['id']}/withdraw",
                    "withdraw",
                    "Withdraw note",
                )
            rows += (
                f"<tr><td>{esc(note['batch_name'])}</td>"
                f"<td>{esc(note['external_id'])}</td>"
                f"<td>{esc(note['labeler_name'])}</td>"
                f"<td>{esc(note['kind'])}</td>"
                f"<td>{esc(note['note_text'])}</td>"
                f"<td>{state}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="7">No item questions or flags yet.</td></tr>'
        percent = (
            f"{report['answered_percent']}% answered"
            if report["answered_percent"] is not None
            else "answered percent undefined (no standing notes)"
        )
        median = (
            f"median answer time {report['median_answer_hours']} hours"
            if report["median_answer_hours"] is not None
            else "median answer time undefined (no standing answered notes)"
        )
        batch_options = "".join(
            f'<option value="{batch["id"]}">{esc(batch["name"])}</option>'
            for batch in self.store.list_batches()
        )
        body = f"""
        <p>A labeler assigned to an item asks a question or flags
        the item, and the leader answers it here. Only an assigned
        labeler can write on an item; the same standing note twice
        is refused. {report["open_count"]} open,
        {report["answered_count"]} answered, {percent}, {median} (the
        middle answered-at minus created-at duration over the standing
        answered notes; open, reopened, and withdrawn notes stay
        outside, and no answer-time target is applied).
        <a href="/item-notes.csv">Notes CSV</a>, or open the
        <a href="/item-notes/print">Printable item questions
        sheet</a>. Every note written, answered, reopened,
        withdrawn, and restored stays on the
        <a href="/item-notes/decisions/print">Printable item-note
        decisions</a> register and its
        <a href="/item-notes/decisions.csv">item-note decisions
        CSV</a>.</p>
        <table><tr><th>Batch</th><th>Item</th><th>Labeler</th>
        <th>Kind</th><th>Note</th><th>State</th><th></th></tr>
        {rows}</table>
        <h2>Ask or flag an item</h2>
        {
            self.form(
                "/item-notes",
                f'<label>Batch <select name="batch_id" required>'
                f'<option value="">Choose a batch</option>'
                f"{batch_options}</select></label> "
                '<label>Item id <input name="external_id" required></label> '
                '<label>Labeler <input name="labeler_name" required></label> '
                '<label><input type="radio" name="kind" value="question" '
                "required> Question</label> "
                '<label><input type="radio" name="kind" value="flag"> '
                "Flag</label> "
                '<label>Note <input name="note_text" required></label>',
                "Write note",
            )
        }
        """
        return self.page("Item questions", body, message, error)

    def item_notes_print_page(self) -> bytes:
        """The item questions as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation.
        Withdrawn notes are named and stay outside the counts; no
        target share is applied."""
        report = self.store.item_notes()
        withdrawn = sum(1 for note in report["notes"] if note["withdrawn_at"])
        percent = report["answered_percent"]
        percent_text = "undefined" if percent is None else f"{percent}%"
        median_text = report["median_answer_hours"] or "undefined"
        rows = ""
        for note in report["notes"]:
            if note["withdrawn_at"]:
                state = f"withdrawn: {esc(note['withdraw_reason'])}"
            elif note["answer_text"]:
                state = (
                    f"answered by {esc(note['answered_by'])}: "
                    f"{esc(note['answer_text'])}"
                )
            else:
                state = "open"
                if note["reopened_reason"]:
                    state += f" (reopened: {esc(note['reopened_reason'])})"
            rows += (
                f"<tr><td>{esc(note['batch_name'])}</td>"
                f"<td>{esc(note['external_id'])}</td>"
                f"<td>{esc(note['labeler_name'])}</td>"
                f"<td>{esc(note['kind'])}</td>"
                f"<td>{esc(note['note_text'])}</td>"
                f"<td>{state}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="6">No item questions or flags yet.</td></tr>'
        body = (
            print_head("Item questions sheet", "56rem")
            + f"""<p class="no-print"><a href="/item-notes">Back to item questions</a>
<a href="/item-notes.csv">Notes CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Item questions sheet</h1>
<p>Labeler questions and flags on items, with the leader's answers.
Withdrawn notes are named and stay outside the counts; no target
share is applied.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Open</td><td>{report["open_count"]}</td></tr>
<tr><td>Answered</td><td>{report["answered_count"]}</td></tr>
<tr><td>Withdrawn (named, outside the counts)</td>
<td>{withdrawn}</td></tr>
<tr><td>Answered share</td><td>{percent_text}</td></tr>
<tr><td>Median answer hours</td><td>{median_text}</td></tr>
</table>
<p>Median answer hours is the middle answered-at minus created-at
duration over the standing answered notes; open, reopened, and
withdrawn notes stay outside, and no answer-time target is
applied.</p>
<h2>Notes</h2>
<table><tr><th>Batch</th><th>Item</th><th>Labeler</th><th>Kind</th>
<th>Note</th><th>State</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
