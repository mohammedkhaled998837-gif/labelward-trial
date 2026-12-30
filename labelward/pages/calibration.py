"""Calibration screen: session consensus and open discussion."""

from typing import TYPE_CHECKING, Protocol

from ..calibration import CalibrationReport
from ..store_batches_types import BatchRow, ItemRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    archived_print_note,
    register_row_actions,
)


class CalibrationStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_items(self, batch_id: int) -> list[ItemRow]: ...

    def calibration(self, batch_id: int) -> CalibrationReport: ...


def _fields(
    items: list[ItemRow],
    session_ref: str = "",
    session_date: str = "",
    facilitator: str = "",
    agreed_label: str = "",
    note: str = "",
) -> str:
    # A correction form carries the recorded text values, so
    # correcting one field cannot rewrite the others from blank;
    # the task and outcome choices stay unpreselected, and a new
    # entry's form is blank throughout.
    options = '<option value="">choose a discussed task</option>'
    for item in items:
        options += f'<option value="{item["id"]}">{esc(item["external_id"])}</option>'
    return (
        "<label>Session reference "
        f'<input name="session_ref" value="{esc(session_ref)}" required></label> '
        "<label>Session date (YYYY-MM-DD) "
        f'<input name="session_date" value="{esc(session_date)}" required></label> '
        "<label>Facilitator "
        f'<input name="facilitator" value="{esc(facilitator)}" required></label> '
        f'<label>Task <select name="item_id" required>{options}</select></label> '
        '<label>Outcome <select name="outcome" required>'
        '<option value="">choose consensus or discussing</option>'
        '<option value="consensus">consensus</option>'
        '<option value="discussing">discussing</option></select></label> '
        "<label>Agreed label (consensus only) "
        f'<input name="agreed_label" value="{esc(agreed_label)}"></label> '
        "<label>Discussion note "
        f'<input name="note" value="{esc(note)}" required></label> '
    )


def _iqr_text(report: CalibrationReport) -> str:
    q1 = report["q1_session_percent_consensus"]
    q3 = report["q3_session_percent_consensus"]
    iqr = report["iqr_session_percent_consensus"]
    if q1 is None or q3 is None or iqr is None:
        return "session consensus quartiles undefined"
    return (
        f"session consensus quartiles {format(q1, 'f')}% to "
        f"{format(q3, 'f')}%, interquartile range {format(iqr, 'f')} "
        "percentage points"
    )


def _median_entries_text(report: CalibrationReport) -> str:
    median = report["median_session_entries"]
    return "undefined" if median is None else format(median, "f")


def _coverage_percent(report: CalibrationReport) -> str:
    percent = report["percent_tasks_discussed"]
    return "undefined" if percent is None else f"{format(percent, 'f')}%"


def _coverage_text(report: CalibrationReport) -> str:
    return (
        f"{report['tasks_discussed']} of {report['batch_tasks']} "
        f"({_coverage_percent(report)})"
    )


def _session_table(report: CalibrationReport) -> str:
    rows = "".join(
        f"<tr><td>{esc(s['session_ref'])}</td><td>{s['standing']}</td>"
        f"<td>{s['consensus']}</td><td>{s['discussing']}</td>"
        f"<td>{format(s['percent_consensus'], 'f')}%</td></tr>"
        for s in report["session_summaries"]
    )
    if not rows:
        rows = '<tr><td colspan="5">No standing session yet.</td></tr>'
    return (
        "<h2>Consensus by session</h2>"
        "<p>Each standing session with its own consensus share "
        "(consensus over standing entries in that session), so a "
        "session that never agreed is not averaged away in the "
        "batch share. Withdrawn entries stay outside these counts.</p>"
        "<table><tr><th>Session</th><th>Standing</th>"
        "<th>Consensus</th><th>Still discussing</th>"
        f"<th>Consensus share</th></tr>{rows}</table>"
    )


class CalibrationPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> CalibrationStore: ...

    def calibration_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.calibration(batch_id)
        items = self.store.list_items(batch_id)
        percent = report["percent_consensus"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median = report["median_session_percent_consensus"]
        median_text = "undefined" if median is None else f"{format(median, 'f')}%"
        discussing = ", ".join(report["discussing_items"]) or "none"
        rows = ""
        for row in report["rows"]:
            base = f"/batch/{batch_id}/calibration/{row['id']}"
            actions, standing = register_row_actions(
                self.form,
                base,
                row["withdrawn"],
                _fields(
                    items,
                    row["session_ref"],
                    row["session_date"],
                    row["facilitator"],
                    row["agreed_label"] or "",
                    row["note"],
                ),
            )
            rows += (
                f"<tr><td>{esc(row['session_ref'])}</td>"
                f"<td>{esc(row['session_date'])}</td>"
                f"<td>{esc(row['facilitator'])}</td>"
                f"<td>{esc(row['external_id'])}</td>"
                f"<td>{esc(row['outcome'])}</td>"
                f"<td>{esc(row['agreed_label'] or '')}</td>"
                f"<td>{esc(row['note'])}</td>"
                f"<td>{standing}</td><td>{actions}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="9">No calibration recorded yet. Record '
                "a discussed task below.</td></tr>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Record each task discussed in a calibration session: the
        session reference, date, and facilitator are yours, and the
        outcome is explicit — consensus carries the agreed label, a
        task still discussing cannot. Nothing is preselected and no
        target share is invented. Standing {report["standing"]},
        consensus {report["consensus"]},
        discussing {report["discussing"]},
        withdrawn {report["withdrawn"]} named beside the total across
        {report["sessions"]} session(s); consensus share
        {percent_text}, median session consensus share {median_text}
        (every standing session weighted equally, beside the
        entry-weighted batch share), median session entries {
            _median_entries_text(report)
        } (the middle standing-entry count across standing
        sessions, the mean of the two middle counts for an even
        number of sessions, after the NIST/SEMATECH e-Handbook of
        Statistical Methods, 1.3.5.1 Measures of Location; every
        standing session weighs equally beside the standing total,
        a session whose entries are all withdrawn stays out,
        undefined when no session stands, and no session size is
        set as a target), {_iqr_text(report)} (inclusive
        linear interpolation, Hyndman &amp; Fan 1996, type 7; no
        spread target is set). Calibration has discussed {
            report["tasks_discussed"]
        } of {report["batch_tasks"]} task(s) in this batch (
            {_coverage_percent(report)}
        ) — a task
        discussed in more than one standing session counts once,
        withdrawn entries do not count, and no coverage target is
        set. Still discussing: {esc(discussing)}.</p>
        <p><a href="/batch/{batch_id}/calibration.csv">Download
        this calibration record as CSV</a>, or open the
        <a href="/batch/{batch_id}/calibration/print">Printable
        calibration sheet</a>, or the
        <a href="/calibration/decisions/print">Printable calibration
        decisions</a> register
        (<a href="/calibration/decisions.csv">calibration decisions
        as CSV</a>) across all batches.</p>
        <table><tr><th>Session</th><th>Date</th><th>Facilitator</th>
        <th>Task</th><th>Outcome</th><th>Agreed label</th>
        <th>Discussion note</th><th>Standing</th>
        <th>Correct / withdraw / restore</th></tr>
        {rows}</table>
        {_session_table(report)}
        <h2>Record discussed task</h2>
        {
            self.form(
                f"/batch/{batch_id}/calibration",
                _fields(items)
                + '<label>Recorded by <input name="actor" required></label>',
                "Record calibration",
            )
        }
        """
        return self.page(f"Calibration — {batch['name']}", body, message, error)

    def calibration_print_page(self, batch_id: int) -> bytes | None:
        """The calibration record as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation. An
        archived batch prints named archived, numbers unchanged."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.calibration(batch_id)
        percent = report["percent_consensus"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median = report["median_session_percent_consensus"]
        median_text = "undefined" if median is None else f"{format(median, 'f')}%"
        discussing = ", ".join(report["discussing_items"]) or "none"
        entry_rows = "".join(
            f"<tr><td>{esc(row['session_ref'])}</td>"
            f"<td>{esc(row['session_date'])}</td>"
            f"<td>{esc(row['facilitator'])}</td>"
            f"<td>{esc(row['external_id'])}</td>"
            f"<td>{esc(row['outcome'])}</td>"
            f"<td>{esc(row['agreed_label'] or '')}</td>"
            f"<td>{esc(row['note'])}</td>"
            f"<td>{'withdrawn' if row['withdrawn'] else 'standing'}</td></tr>"
            for row in report["rows"]
        )
        if not entry_rows:
            entry_rows = '<tr><td colspan="8">No calibration recorded yet.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"Calibration sheet: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/calibration">
Back to calibration</a>
<a href="/batch/{batch_id}/calibration.csv">
Download this calibration record as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Calibration sheet</h1>
<p>Batch {esc(batch["name"])}.{archived} Each task discussed in a
calibration session, with its explicit outcome: consensus carries
the agreed label, a task still discussing cannot. Withdrawn entries
are named and stay outside the counts; no target share is applied.
Still discussing: {esc(discussing)}; median session consensus share {median_text}
weights every standing session equally, beside the entry-weighted
batch share; median session entries {_median_entries_text(report)}
is the middle standing-entry count across standing sessions (the
mean of the two middle counts for an even number of sessions,
after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location), every standing session weighing
equally beside the standing total, a session whose entries are
all withdrawn staying out, undefined when no session stands, and
no session size set as a target; {_iqr_text(report)} (inclusive linear interpolation,
Hyndman &amp; Fan 1996, type 7; no spread target is set).</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Standing entries</td><td>{report["standing"]}</td></tr>
<tr><td>Consensus</td><td>{report["consensus"]}</td></tr>
<tr><td>Still discussing</td><td>{report["discussing"]}</td></tr>
<tr><td>Withdrawn (named, outside the counts)</td>
<td>{report["withdrawn"]}</td></tr>
<tr><td>Sessions (standing)</td><td>{report["sessions"]}</td></tr>
<tr><td>Consensus share</td><td>{percent_text}</td></tr>
<tr><td>Median session consensus share</td><td>{median_text}</td></tr>
<tr><td>Median session entries</td>
<td>{_median_entries_text(report)}</td></tr>
<tr><td>Session consensus quartiles and IQR</td>
<td>{_iqr_text(report)}</td></tr>
<tr><td>Tasks discussed in calibration</td>
<td>{_coverage_text(report)}</td></tr>
</table>
<p>Coverage counts each distinct task with a standing entry once,
however many sessions discussed it, over every task in the batch;
withdrawn entries do not count and no coverage target is set.</p>
{_session_table(report)}
<h2>Entries</h2>
<table><tr><th>Session</th><th>Date</th><th>Facilitator</th>
<th>Task</th><th>Outcome</th><th>Agreed label</th>
<th>Discussion note</th><th>Standing</th></tr>{entry_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
