"""Client feedback screen: what the client sent back, by severity."""

from typing import TYPE_CHECKING, Protocol

from ..client_feedback import FeedbackReport
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    archived_print_note,
    register_row_actions,
)


class FeedbackStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def client_feedback(self, batch_id: int) -> FeedbackReport: ...


def _fields(
    reference: str = "",
    received: str = "",
    summary: str = "",
    addressed_date: str = "",
    addressed_by: str = "",
    response: str = "",
) -> str:
    # A correction form carries the recorded text values, so
    # correcting one field cannot rewrite the others from blank;
    # severity and state stay unpreselected, and a new item's
    # form is blank throughout.
    return (
        f'<label>Reference <input name="reference" value="{esc(reference)}" '
        "required></label> "
        "<label>Received date (YYYY-MM-DD) "
        f'<input name="received_date" value="{esc(received)}" required></label> '
        f'<label>Summary <input name="summary" value="{esc(summary)}" '
        "required></label> "
        '<label>Severity <select name="severity" required>'
        '<option value="">choose minor, major, or blocking</option>'
        '<option value="minor">minor</option>'
        '<option value="major">major</option>'
        '<option value="blocking">blocking</option></select></label> '
        '<label>State <select name="state" required>'
        '<option value="">choose open or addressed</option>'
        '<option value="open">open</option>'
        '<option value="addressed">addressed</option></select></label> '
        "<label>Addressed date (addressed only) "
        f'<input name="addressed_date" value="{esc(addressed_date)}"></label> '
        "<label>Addressed by (addressed only) "
        f'<input name="addressed_by" value="{esc(addressed_by)}"></label> '
        "<label>Response sent (addressed only) "
        f'<input name="response" value="{esc(response)}"></label> '
    )


class ClientFeedbackPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> FeedbackStore: ...

    def client_feedback_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.client_feedback(batch_id)
        percent = report["percent_addressed"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median_days = report["median_days_to_address"]
        median_text = "undefined" if median_days is None else format(median_days, "f")
        by_severity = report["open_by_severity"]
        open_refs = ", ".join(report["open_references"]) or "none"
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/client-feedback/{row['id']}"
            actions, standing = register_row_actions(
                self.form,
                base,
                row["withdrawn"],
                _fields(
                    row["reference"],
                    row["received_date"],
                    row["summary"],
                    row["addressed_date"] or "",
                    row["addressed_by"] or "",
                    row["response"] or "",
                ),
            )
            rows += (
                f"<tr><td>{esc(row['reference'])}</td>"
                f"<td>{esc(row['received_date'])}</td>"
                f"<td>{esc(row['summary'])}</td>"
                f"<td>{esc(row['severity'])}</td><td>{esc(row['state'])}</td>"
                f"<td>{esc(row['addressed_date'] or '')}</td>"
                f"<td>{esc(row['addressed_by'] or '')}</td>"
                f"<td>{esc(row['response'] or '')}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="10">No client feedback recorded yet. '
                "Record what the client sent back on this delivery."
                "</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Record what the client sent back on this delivered batch:
        reference, received date, and summary as written, with the
        severity you record plainly as minor, major, or blocking —
        nothing is preselected and no response deadline is invented.
        Standing {report["standing"]}, open {report["open"]},
        addressed {report["addressed"]}, withdrawn
        {report["withdrawn"]} named beside the total; addressed
        share {percent_text}; median days to address {median_text}
        (addressed date minus received date over standing addressed
        items). Open by severity: blocking
        {by_severity["blocking"]}, major {by_severity["major"]},
        minor {by_severity["minor"]}. Open now: {esc(open_refs)}.</p>
        <p><a href="/batch/{batch_id}/client-feedback.csv">Download
        this feedback as CSV</a>, or open the
        <a href="/batch/{batch_id}/client-feedback/print">Printable
        client feedback</a> sheet, the
        <a href="/client-feedback/decisions/print">Printable client
        feedback decisions</a> register, or its
        <a href="/client-feedback/decisions.csv">decisions CSV</a>.</p>
        <table><tr><th>Reference</th><th>Received</th><th>Summary</th>
        <th>Severity</th><th>State</th><th>Addressed date</th>
        <th>Addressed by</th><th>Response</th><th>Standing</th>
        <th>Correct / withdraw / restore</th></tr>{rows}</table>
        <h2>Record feedback</h2>
        {
            self.form(
                f"/batch/{batch_id}/client-feedback",
                _fields() + '<label>Recorded by <input name="actor" required></label>',
                "Record feedback",
            )
        }
        """
        return self.page(f"Client feedback — {batch['name']}", body, message, error)

    def client_feedback_print_page(self, batch_id: int) -> bytes | None:
        """The feedback report as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.client_feedback(batch_id)
        percent = report["percent_addressed"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median_days = report["median_days_to_address"]
        median_text = "undefined" if median_days is None else format(median_days, "f")
        by_severity = report["open_by_severity"]
        open_refs = ", ".join(report["open_references"]) or "none"
        archived = archived_print_note(batch["archived_at"])
        rows = ""
        for row in report["rows"]:
            standing = "withdrawn" if row["withdrawn"] else "standing"
            rows += (
                f"<tr><td>{esc(row['reference'])}</td>"
                f"<td>{esc(row['received_date'])}</td>"
                f"<td>{esc(row['summary'])}</td>"
                f"<td>{esc(row['severity'])}</td><td>{esc(row['state'])}</td>"
                f"<td>{esc(row['addressed_date'] or '')}</td>"
                f"<td>{esc(row['addressed_by'] or '')}</td>"
                f"<td>{esc(row['response'] or '')}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="9">No client feedback recorded yet. '
                "Record what the client sent back on this delivery."
                "</td></tr>"
            )
        body = (
            print_head(f"Client feedback: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/client-feedback">
Back to client feedback</a>
<a href="/batch/{batch_id}/client-feedback.csv">
Download this feedback as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Client feedback</h1>
<p>Batch {esc(batch["name"])}.{archived} What the client sent back
on this delivered batch, as recorded: severity plainly minor,
major, or blocking, nothing preselected and no response deadline
invented. Standing {report["standing"]}, open {report["open"]},
addressed {report["addressed"]}, withdrawn {report["withdrawn"]}
named beside the total; addressed share {percent_text};
median days to address {median_text} (addressed date minus
received date over standing addressed items). Open by
severity: blocking {by_severity["blocking"]},
major {by_severity["major"]}, minor {by_severity["minor"]}.
Open now:
{esc(open_refs)}.</p>
<table><tr><th>Reference</th><th>Received</th><th>Summary</th>
<th>Severity</th><th>State</th><th>Addressed date</th>
<th>Addressed by</th><th>Response</th><th>Standing</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
