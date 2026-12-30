"""Training screens: session list and one session."""

from ..number_text import exact_decimal_text
from ..store_training_types import median_improvement_points
from .common import esc
from .guide_types import GuidePageContract, PageMessage


class GuideTrainingPagesMixin(GuidePageContract):
    def training_page(
        self, message: PageMessage = None, error: PageMessage = None
    ) -> bytes:
        labeler_options = "".join(
            f'<option value="{entry["id"]}">{esc(entry["name"])}</option>'
            for entry in self.store.list_labelers()
        )
        batch_options = '<option value="">All batches</option>' + "".join(
            f'<option value="{b["id"]}">{esc(b["name"])}</option>'
            for b in self.store.list_batches()
        )
        sessions = self.store.list_training_sessions()
        median = median_improvement_points(sessions)
        median_text = (
            "undefined" if median is None else exact_decimal_text(median) + " points"
        )
        rows = ""
        for session in sessions:
            bar = (
                "bar met"
                if session["bar_met"]
                else "bar not met"
                if session["bar_met"] is False
                else "bar not judged yet"
            )
            rows += (
                f'<tr><td><a href="/training/{session["id"]}">'
                f"{esc(session['name'])}</a></td>"
                f"<td>{esc(session['labeler_name'])}</td>"
                f"<td>{esc(session['status'])}</td>"
                f"<td>{session['before_matched']}/"
                f"{session['before_compared']}</td>"
                f"<td>{session['after_matched']}/"
                f"{session['after_answered']} of {session['total']}</td>"
                f"<td>{esc(session['bar_name'])} "
                f"{session['bar_percent']:.2f}% — {bar}</td></tr>"
            )
        body = f"""
        <p>Training is built from adjudicated disagreements the
        labeler took part in, re-labeled blind. Before is their
        original match on exactly those tasks; after is the blind
        re-label on the same tasks. The bar is named and set by you;
        nothing is preselected. Training answers never enter
        production finals or agreement.
        Median improvement {median_text} is the median
        after-minus-before change in
        percentage points over completed sessions only (the middle
        value after sorting, or the mean of the two middle values;
        NIST/SEMATECH e-Handbook 1.3.5.1), undefined when no session
        is completed; no improvement target is set.</p>
        <p><a href="/training/print">Printable training sessions</a>,
        or <a href="/training.csv">Download training sessions as
        CSV</a>. The <a href="/training/decisions/print">Printable
        training decisions</a> register
        (<a href="/training/decisions.csv">Training decisions
        CSV</a>) lists every recorded creation, cancellation,
        reopening, and completion, newest first.</p>
        <table><tr><th>Session</th><th>Labeler</th><th>Status</th>
        <th>Before</th><th>After</th><th>Bar</th></tr>
        {rows or '<tr><td colspan="6">No training sessions yet.</td></tr>'}
        </table>
        <h2>New training session</h2>
        {
            self.form(
                "/training",
                f'<label>Labeler <select name="labeler_id">'
                f"{labeler_options}</select></label> "
                f'<label>Scope <select name="batch_id">{batch_options}</select></label>'
                ' <label>Session name <input name="name" required></label> '
                '<label>Bar name <input name="bar_name" required></label> '
                '<label>Bar percent <input name="bar_percent" type="number" '
                'min="0" max="100" step="any" required></label> '
                '<label>Set up by <input name="created_by" required></label> '
                "<label>Training recorded date (YYYY-MM-DD; blank = today) "
                '<input name="recorded_date" type="date"></label> '
                '<label><input type="checkbox" name="confirm_zero_bar" value="1"> '
                "I confirm a 0% bar if entered</label>",
                "Create training from adjudicated disagreements",
            )
        }
        """
        return self.page("Training", body, message, error)

    def training_session_page(
        self, session_id: int, message: PageMessage = None, error: PageMessage = None
    ) -> bytes | None:
        session = self.store.get_training_session(session_id)
        if not session:
            return None
        # Blind: the exercise screen shows the task and the label
        # choices only — never the final or the adjudication reason.
        exercise_rows = ""
        for exercise in session["exercises"]:
            radios = "".join(
                f'<label><input type="radio" name="label" '
                f'value="{esc(label)}"> {esc(label)}</label> '
                for label in exercise["label_set"]
            )
            answer_form = self.form(
                f"/training/exercise/{exercise['id']}/answer",
                radios + f'<label>Answered by <input name="actor" '
                f'value="{esc(session["labeler_name"])}" required></label>',
                "Submit blind re-label",
            )
            withdraw = ""
            if exercise["answer_label"] is not None:
                withdraw = self.form(
                    f"/training/exercise/{exercise['id']}/withdraw",
                    '<label>Withdrawn by <input name="actor" required></label>',
                    "Withdraw answer (re-answer)",
                )
            remove = ""
            if exercise["answer_label"] is None:
                remove = self.form(
                    f"/training/exercise/{exercise['id']}/remove",
                    '<label>Why <input name="reason" required></label> '
                    '<label>Removed by <input name="actor" required></label>',
                    "Remove unanswered exercise",
                )
            exercise_rows += (
                f"<tr><td>{esc(exercise['batch_name'])} task "
                f"{esc(exercise['external_id'])}</td>"
                f'<td dir="auto">{esc(exercise["text"] or exercise["image"] or "")}'
                f"</td><td>{esc(exercise['answer_label'] or 'not answered yet')}"
                f"{answer_form}{withdraw}{remove}</td></tr>"
            )
        bar = (
            "bar met"
            if session["bar_met"]
            else "bar not met"
            if session["bar_met"] is False
            else "bar not judged yet (set incomplete)"
        )
        body = f"""
        <p>{esc(session["labeler_name"])} · {esc(session["status"])} ·
        attendance: {esc(session["attended_at"] or "not recorded")}
        {
            ("by " + esc(session["attended_recorded_by"]))
            if session["attended_recorded_by"]
            else ""
        }.
        Before {session["before_matched"]}/{session["before_compared"]};
        after {session["after_matched"]}/{session["after_answered"]}
        of {session["total"]} exercises. Bar:
        {esc(session["bar_name"])} {session["bar_percent"]:.2f}% — {bar}.</p>
        <p>Blind re-label: finals and adjudication reasons are not
        shown here. Training answers are not production answers.</p>
        <p><a href="/training/{session_id}/print">Printable
        training sheet</a>, or
        <a href="/training/{session_id}/print.csv">Download this
        training sheet as CSV</a>.</p>
        <table><tr><th>Task</th><th>Content</th><th>Your re-label</th></tr>
        {exercise_rows}</table>
        <h2>Attendance and completion</h2>
        {
            self.form(
                f"/training/{session_id}/attendance",
                "<label>Attendance recorded by "
                '<input name="recorded_by" required></label>',
                "Mark attendance by name",
            )
        }
        {
            self.form(
                f"/training/{session_id}/complete",
                '<label>Completed by <input name="actor" required></label>',
                "Complete session (whole set answered)",
            )
        }
        <h2>Correct this session</h2>
        {
            self.form(
                f"/training/{session_id}/bar",
                '<label>Bar name <input name="bar_name" required></label> '
                '<label>Bar percent <input name="bar_percent" type="number" '
                'min="0" max="100" step="any" required></label> '
                '<label>Why <input name="reason" required></label> '
                '<label>Corrected by <input name="actor" required></label>',
                "Correct the bar (old bar stays in events)",
            )
        }
        {
            self.form(
                f"/training/{session_id}/cancel",
                '<label>Why <input name="reason" required></label> '
                '<label>Cancelled by <input name="actor" required></label>',
                "Cancel session (answers kept, marked cancelled)",
            )
        }
        {
            self.form(
                f"/training/{session_id}/reopen",
                '<label>Why reopen <input name="reason" required></label> '
                '<label>Reopened by <input name="actor" required></label>',
                "Reopen session",
            )
        }
        """
        return self.page(f"Training — {session['name']}", body, message, error)
