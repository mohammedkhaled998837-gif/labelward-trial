"""Printable training session sheet: same session, clean page, blind.

The sheet and its CSV read the same get_training_session as the
session screen, so no second calculation can drift. Neither carries
the adjudicated answer or its reason: the blind re-label stays blind
on paper, before and after completion.
"""

import io
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..number_text import exact_decimal_text
from ..store_common import _csv_cell
from ..store_training_types import TrainingSessionRow, median_improvement_points
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class TrainingPrintStore(Protocol):
    def get_training_session(self, session_id: int) -> TrainingSessionRow | None: ...

    def list_training_sessions(self) -> list[TrainingSessionRow]: ...


def _percent(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.2f}%"


def _bar(session: TrainingSessionRow) -> str:
    if session["bar_met"]:
        return "bar met"
    if session["bar_met"] is False:
        return "bar not met"
    return "bar not judged yet (set incomplete)"


class TrainingPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> TrainingPrintStore: ...

    def training_print_page(self, session_id: int) -> bytes | None:
        session = self.store.get_training_session(session_id)
        if not session:
            return None
        rows = "".join(
            f"<tr><td>{esc(exercise['batch_name'])} task "
            f"{esc(exercise['external_id'])}</td>"
            f'<td dir="auto">{esc(exercise["text"] or exercise["image"] or "")}</td>'
            f"<td>{esc(exercise['before_label'] or 'not recorded')}</td>"
            f"<td>{esc(exercise['answer_label'] or 'not answered yet')}</td>"
            f"<td>{esc(exercise['answered_at'] or '')}</td></tr>"
            for exercise in session["exercises"]
        )
        if not rows:
            rows = '<tr><td colspan="5">No exercises in this session.</td></tr>'
        before = (
            f"{session['before_matched']}/{session['before_compared']} "
            f"({_percent(session['before_percent'])})"
        )
        after = (
            f"{session['after_matched']}/{session['after_answered']} "
            f"of {session['total']} ({_percent(session['after_percent'])})"
        )
        cancelled = (
            f" Cancelled by {esc(session['cancelled_by'] or '')}: "
            f"{esc(session['cancel_reason'] or '')}."
            if session["status"] == "cancelled"
            else ""
        )
        body = (
            print_head(f"Training sheet: {esc(session['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/training/{session_id}">
Back to training session</a>
<a href="/training/{session_id}/print.csv">
Download this training sheet as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Training sheet</h1>
<p>Session {esc(session["name"])} for {esc(session["labeler_name"])},
status {esc(session["status"])}, set up by
{esc(session["created_by"])}; attendance
{esc(session["attended_at"] or "not recorded")}{cancelled}
Before is the original match on exactly these tasks; after is the
blind re-label match on the same tasks. The adjudicated answer and
its reason are not shown, so the sheet stays blind. Training answers
are not production answers.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Exercises</td><td>{session["total"]}</td></tr>
<tr><td>Before</td><td>{before}</td></tr>
<tr><td>After</td><td>{after}</td></tr>
<tr><td>Bar</td><td>{esc(session["bar_name"])}
{session["bar_percent"]:.2f}% — {_bar(session)}</td></tr>
</table>
<h2>Exercises</h2>
<table><tr><th>Task</th><th>Content</th><th>Original label</th>
<th>Blind re-label</th><th>Answered at</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def training_print_csv(self, session_id: int) -> str | None:
        session = self.store.get_training_session(session_id)
        if not session:
            return None
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "session",
                "labeler",
                "status",
                "before_matched",
                "before_compared",
                "before_percent",
                "after_matched",
                "after_answered",
                "total",
                "after_percent",
                "bar_name",
                "bar_percent",
                "bar_met",
                "batch",
                "external_id",
                "before_label",
                "answer_label",
                "answered_at",
            ]
        )
        bar_met = (
            "yes"
            if session["bar_met"]
            else "no"
            if session["bar_met"] is False
            else "not judged"
        )
        for exercise in session["exercises"]:
            writer.writerow(
                [
                    _csv_cell(session["name"]),
                    _csv_cell(session["labeler_name"]),
                    session["status"],
                    session["before_matched"],
                    session["before_compared"],
                    _percent(session["before_percent"]).rstrip("%"),
                    session["after_matched"],
                    session["after_answered"],
                    session["total"],
                    _percent(session["after_percent"]).rstrip("%"),
                    _csv_cell(session["bar_name"]),
                    f"{session['bar_percent']:.2f}",
                    bar_met,
                    _csv_cell(exercise["batch_name"]),
                    _csv_cell(exercise["external_id"]),
                    _csv_cell(exercise["before_label"] or ""),
                    _csv_cell(exercise["answer_label"] or ""),
                    exercise["answered_at"] or "",
                ]
            )
        return out.getvalue()

    def trainings_print_page(self) -> bytes:
        sessions = self.store.list_training_sessions()
        counts = {
            status: sum(1 for s in sessions if s["status"] == status)
            for status in ("completed", "open", "cancelled")
        }
        bar_met = sum(1 for s in sessions if s["bar_met"])
        median = median_improvement_points(sessions)
        median_text = (
            "undefined" if median is None else exact_decimal_text(median) + " points"
        )
        rows = "".join(
            f"<tr><td>{esc(s['name'])}</td><td>{esc(s['labeler_name'])}</td>"
            f"<td>{esc(s['status'])}"
            + (
                f" by {esc(s['cancelled_by'] or '')}: {esc(s['cancel_reason'] or '')}"
                if s["status"] == "cancelled"
                else ""
            )
            + f"</td><td>{s['before_matched']}/{s['before_compared']} "
            f"({_percent(s['before_percent'])})</td>"
            f"<td>{s['after_matched']}/{s['after_answered']} of {s['total']} "
            f"({_percent(s['after_percent'])})</td>"
            f"<td>{esc(s['bar_name'])} {s['bar_percent']:.2f}% — "
            f"{_bar(s)}</td></tr>"
            for s in sessions
        )
        if not rows:
            rows = '<tr><td colspan="6">No training sessions yet.</td></tr>'
        body = (
            print_head("Printable training sessions", "56rem")
            + f"""<p class="no-print"><a href="/training">Back to training</a>
<a href="/training.csv">Download training sessions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable training sessions</h1>
<p>Sessions {len(sessions)} · Completed {counts["completed"]} ·
Open {counts["open"]} · Cancelled {counts["cancelled"]} ·
Bar met {bar_met}. Median improvement {median_text} is the
median after-minus-before change in percentage points over
completed sessions only (NIST/SEMATECH e-Handbook 1.3.5.1),
undefined when no session is completed. Before is the original match on exactly the
session's tasks; after is the blind re-label match on the same
tasks, undefined until answered. Cancelled sessions stay named
with their reason, outside the judged counts. The adjudicated
answer and its reason are not shown, so the list stays blind.
Training answers are not production answers.</p>
<table><tr><th>Session</th><th>Labeler</th><th>Status</th>
<th>Before</th><th>After</th><th>Bar</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def trainings_csv(self) -> str:
        sessions = self.store.list_training_sessions()
        median = median_improvement_points(sessions)
        median_text = "undefined" if median is None else exact_decimal_text(median)
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "session",
                "labeler",
                "status",
                "before_matched",
                "before_compared",
                "before_percent",
                "after_matched",
                "after_answered",
                "total",
                "after_percent",
                "bar_name",
                "bar_percent",
                "bar_met",
                "median_improvement_points",
                "cancelled_by",
                "cancel_reason",
            ]
        )
        for s in sessions:
            writer.writerow(
                [
                    _csv_cell(s["name"]),
                    _csv_cell(s["labeler_name"]),
                    s["status"],
                    s["before_matched"],
                    s["before_compared"],
                    _percent(s["before_percent"]).rstrip("%"),
                    s["after_matched"],
                    s["after_answered"],
                    s["total"],
                    _percent(s["after_percent"]).rstrip("%"),
                    _csv_cell(s["bar_name"]),
                    f"{s['bar_percent']:.2f}",
                    "yes"
                    if s["bar_met"]
                    else "no"
                    if s["bar_met"] is False
                    else "not judged",
                    median_text,
                    _csv_cell(s["cancelled_by"] or ""),
                    _csv_cell(s["cancel_reason"] or ""),
                ]
            )
        return out.getvalue()
