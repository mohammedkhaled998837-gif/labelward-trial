"""Screen page methods split from web.py; behavior unchanged."""

from typing import TYPE_CHECKING, Protocol

from ..labeler_print import labeler_print_csv as _labeler_print_csv
from ..labeler_print import labeler_report, median_assignments_per_batch_text
from ..labelers_sheet import (
    RosterRow,
    median_assignments_per_active_labeler,
    median_open_assignments_per_active_labeler,
    roster_csv,
    roster_rows,
)
from ..number_text import exact_decimal_text
from ..store_admin_labelers import LabelerMergeRow
from ..store_batches_assign import LabelerQueueRow
from ..store_batches_labelers import LabelerRow
from ..store_common import joined_text
from .common import PagesShellContract, esc
from .labeler_queue_print import median_open_assignments_per_batch_text
from .print_style import PRINT_SIGN_FOOTER, print_head

# The real store rows these pages read, named as the screens name them.
Labeler = LabelerRow
LabelerAssignment = LabelerQueueRow
LabelerMerge = LabelerMergeRow


class LabelersStore(Protocol):
    """The store surface the labeler pages use."""

    def list_labelers(self) -> list[Labeler]: ...

    def get_labeler(self, labeler_id: int) -> Labeler | None: ...

    def assignments_for_labeler(self, labeler_id: int) -> list[LabelerAssignment]: ...

    def list_labeler_merges(self) -> list[LabelerMerge]: ...


class LabelersPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> LabelersStore: ...

    def labelers_page(
        self, message: str | None = None, error: str | None = None
    ) -> bytes:
        rows = ""
        for labeler in self.store.list_labelers():
            queue = self.store.assignments_for_labeler(labeler["id"])
            pending = sum(1 for a in queue if a["status"] in ("pending", "rework"))
            if labeler.get("status") == "left":
                standing = (
                    f"left {esc(labeler['left_at'])}: "
                    f"{esc(labeler['left_reason'])} "
                    f"(recorded by {esc(labeler['left_by'])})"
                )
                standing_form = self.form(
                    f"/labelers/{labeler['id']}/left-date",
                    "<label>Left date (YYYY-MM-DD) "
                    f'<input name="left_date" type="date" required '
                    f'value="{esc(labeler.get("left_date") or "")}"></label>',
                    "Correct left date",
                ) + self.form(
                    f"/labelers/{labeler['id']}/reactivate",
                    "<label>Why active again "
                    '<input name="reason" required></label> '
                    "<label>Recorded by "
                    '<input name="recorded_by" required></label>',
                    "Reactivate (undo the leaving record)",
                )
            else:
                standing = "active"
                standing_form = self.form(
                    f"/labelers/{labeler['id']}/left",
                    "<label>Why they left "
                    '<input name="reason" required></label> '
                    "<label>Recorded by "
                    '<input name="recorded_by" required></label> '
                    "<label>Left date (YYYY-MM-DD; blank = today) "
                    '<input name="left_date" type="date"></label>',
                    "Record as left (answers stay, no new assignments)",
                )
            joined = joined_text(labeler.get("joined_date"))
            rows += (
                f'<tr><td><a href="/labeler/{labeler["id"]}">'
                f"{esc(labeler['name'])}</a></td>"
                f"<td>{standing}<br>joined {esc(joined)}</td>"
                f"<td>{len(queue)}</td>"
                f"<td>{pending}</td><td>"
                + self.form(
                    f"/labelers/{labeler['id']}/rename",
                    f'<input name="name" value="{esc(labeler["name"])}" '
                    'aria-label="New name">',
                    "Rename",
                )
                + self.form(
                    f"/labelers/{labeler['id']}/joined-date",
                    "<label>Joined date (YYYY-MM-DD) "
                    f'<input name="joined_date" type="date" required '
                    f'value="{esc(labeler.get("joined_date") or "")}"></label>',
                    "Correct joined date",
                )
                + standing_form
                + "</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="5">No labelers yet.</td></tr>'
        options = "".join(
            f'<option value="{entry["id"]}">{esc(entry["name"])}</option>'
            for entry in self.store.list_labelers()
        )
        merges = "".join(
            f"<li>Merge #{m['id']}: labeler {m['merged_id']} into "
            f"{m['keep_id']} at {esc(m['created_at'])}"
            + (" (undone)" if m["undone_at"] else "")
            + self.form(
                f"/labelers/merge/{m['id']}/undo",
                '<label>Undone by <input name="actor"></label>',
                "Undo merge",
            )
            + "</li>"
            for m in self.store.list_labeler_merges()
        )
        roster = self._roster()
        median = median_assignments_per_active_labeler(roster)
        median_text = "undefined" if median is None else exact_decimal_text(median)
        open_median = median_open_assignments_per_active_labeler(roster)
        open_median_text = (
            "undefined" if open_median is None else exact_decimal_text(open_median)
        )
        body = f"""
        <p><a href="/labelers/print">Printable labelers roster</a>
        <a href="/labelers.csv">Download CSV</a>
        <a href="/labelers/status-history/print">Printable labeler
        departures and reactivations</a>
        <a href="/labelers/status-history.csv">Labeler departures
        and reactivations (CSV)</a></p>
        <p>Median assignments per active labeler {median_text}: the
        middle assignment count over active labelers (mean of the two
        middle counts for an even count), each active labeler weighted
        equally, after the NIST/SEMATECH e-Handbook of Statistical
        Methods, 1.3.5.1 Measures of Location. Labelers recorded as
        left stay out; with no active labeler it is undefined, never
        0, and no typical workload is set for you.
        Median open assignments per active labeler {open_median_text}: the
        middle open (pending or rework) count over active labelers
        (mean of the two middle counts for an even count), each
        active labeler weighted equally, after the NIST/SEMATECH
        e-Handbook of Statistical Methods, 1.3.5.1 Measures of
        Location. Labelers recorded as left stay out; with no
        active labeler it is undefined, never 0, and no typical
        open workload is set for you.</p>
        <table><tr><th>Labeler</th><th>Standing</th><th>Assignments</th>
        <th>Open</th><th>Correct</th></tr>{rows}</table>
        <h2>Correct swapped names</h2>
        {
            self.form(
                "/labelers/swap",
                f'<label>First <select name="first_id">{options}</select></label> '
                f'<label>Second <select name="second_id">{options}</select></label> '
                '<label>Corrected by <input name="actor"></label>',
                "Swap names (answers stay with their labeler records)",
            )
        }
        <p><a href="/labelers/name-swaps/print">Printable labeler
        name swaps</a> <a href="/labelers/name-swaps.csv">Labeler
        name swaps (CSV)</a></p>
        <h2>Merge two records of the same person</h2>
        {
            self.form(
                "/labelers/merge",
                f'<label>Keep <select name="keep_id">{options}</select></label> '
                f'<label>Merge in <select name="merged_id">{options}</select></label> '
                '<label>Merged by <input name="actor"></label>',
                "Merge labelers",
            )
        }
        <p><a href="/labelers/merges/print">Printable labeler merges</a>
        <a href="/labelers/merges.csv">Labeler merges (CSV)</a> ·
        <a href="/labelers/merge-decisions/print">Printable labeler
        merge decisions</a> ·
        <a href="/labelers/merge-decisions.csv">Labeler merge
        decisions (CSV)</a></p>
        <ul>{merges}</ul>
        <h2>Remove a labeler with no work</h2>
        {
            self.form(
                "/labelers/remove",
                f'<label>Labeler <select name="labeler_id">{options}</select></label>',
                "Remove labeler (refused if they have work)",
            )
        }
        <h2>Add a labeler</h2>
        {
            self.form(
                "/labelers",
                '<label>Name <input name="name" required></label> '
                "<label>Joined date (YYYY-MM-DD; blank = not recorded) "
                '<input name="joined_date" type="date"></label>',
                "Add labeler",
            )
        }
        """
        return self.page("Labelers", body, message, error)

    def _roster(self) -> list[RosterRow]:
        labelers = self.store.list_labelers()
        queues = [
            self.store.assignments_for_labeler(labeler["id"]) for labeler in labelers
        ]
        return roster_rows(labelers, queues)

    def labelers_csv(self) -> bytes:
        """The roster as CSV: the same rows as the screen and print."""
        return roster_csv(self._roster())

    def labelers_print_page(self) -> bytes:
        """The roster as a clean printed sheet: same records and
        queues as the Labelers screen, no form. Left labelers stay
        named with their recorded reason, as on screen."""
        rows = self._roster()
        active = sum(1 for r in rows if r["standing"] == "active")
        median = median_assignments_per_active_labeler(rows)
        median_text = "undefined" if median is None else exact_decimal_text(median)
        open_median = median_open_assignments_per_active_labeler(rows)
        open_median_text = (
            "undefined" if open_median is None else exact_decimal_text(open_median)
        )
        body_rows = (
            "".join(
                f"<tr><td>{esc(r['labeler'])}</td>"
                f"<td>{esc(r['standing'])}<br>joined {esc(r['joined'])}</td>"
                f"<td>{r['assignments']}</td><td>{r['open']}</td></tr>"
                for r in rows
            )
            or '<tr><td colspan="4">No labelers yet.</td></tr>'
        )
        body = (
            print_head("Printable labelers roster", "56rem")
            + f"""<p class="no-print"><a href="/labelers">Back to labelers</a>
<a href="/labelers.csv">Download CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labelers roster</h1>
<p>Labelers {len(rows)}. Active {active}. Left {len(rows) - active}.
Assignments {sum(r["assignments"] for r in rows)}.
Open {sum(r["open"] for r in rows)} (pending or rework, as on the
Labelers screen).
Median assignments per active labeler {median_text}: the middle
assignment count over active labelers
(mean of the two middle counts for an even count), each active
labeler weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location; labelers
recorded as left stay out, and with no active labeler it is
undefined, never 0.
Median open assignments per active labeler {open_median_text}: the
middle open (pending or rework) count
over active labelers (mean of the two middle counts for an even
count), each active labeler weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; labelers recorded as left stay out, with
no active labeler it is undefined, never 0, and no typical open
workload is set for you.</p>
<table><tr><th>Labeler</th><th>Standing</th><th>Assignments</th>
<th>Open</th></tr>{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def labeler_page(
        self,
        labeler_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        labeler = self.store.get_labeler(labeler_id)
        if not labeler:
            return None
        queue = self.store.assignments_for_labeler(labeler_id)
        report = labeler_report(queue)
        median_text = median_assignments_per_batch_text(
            report["median_assignments_per_batch"]
        )
        open_median_text = median_open_assignments_per_batch_text(queue)
        rows = ""
        for a in queue:
            action = (
                f'<a href="/assignment/{a["id"]}">Open</a>'
                if a["status"] in ("pending", "rework", "submitted")
                else ""
            )
            rows += (
                f"<tr><td>{esc(a['batch_name'])}</td>"
                f"<td>{esc(a['external_id'])}</td>"
                f'<td dir="auto">{esc((a["text"] or a["image"] or "")[:80])}</td>'
                f"<td>{esc(a['kind'])}</td><td>{esc(a['status'])}</td>"
                f"<td>{action}</td></tr>"
            )
        body = f"""
        <p><a href="/labeler/{labeler_id}/print">Printable labeler
        report</a> · <a href="/labeler/{labeler_id}/queue/print">Printable
        labeler queue</a> · <a href="/labeler/{labeler_id}/queue.csv">Queue
        (CSV)</a></p>
        <p>Your queue shows only your own work. On a double-labeled task you
        never see the other labeler's answer before submitting yours.</p>
        <p>Assignments {report["assigned"]} across {len(report["batches"])}
        batches. Median assignments per batch: {median_text} (the middle
        per-batch assignment count, or the mean of the two middle counts
        for an even number of batches, after the NIST/SEMATECH e-Handbook
        of Statistical Methods, 1.3.5.1 Measures of Location; every batch
        with at least one of your assignments counts once, and no
        assignments means undefined, never 0; no typical batch size is
        set). Median open assignments per batch: {open_median_text}
        (the middle open count — pending plus rework — per batch in
        your queue, each such batch weighted equally; a batch in your
        queue with nothing open counts its recorded zero, and with no
        assignments it is undefined, never 0; no typical open count
        is set).</p>
        <table><tr><th>Batch</th><th>Task</th><th>Content</th><th>Kind</th>
        <th>Status</th><th></th></tr>{
            rows or '<tr><td colspan="6">Nothing assigned.</td></tr>'
        }</table>
        """
        return self.page(f"Queue — {labeler['name']}", body, message, error)

    def labeler_print_csv(self, labeler_id: int) -> bytes | None:
        labeler = self.store.get_labeler(labeler_id)
        if not labeler:
            return None
        report = labeler_report(self.store.assignments_for_labeler(labeler_id))
        return _labeler_print_csv(labeler, report)

    def labeler_print_page(self, labeler_id: int) -> bytes | None:
        """One labeler's standing and workload as a clean printed
        page, reading the same record and queue the labeler screen
        shows. No editing controls or navigation; the submitted
        share and median assignments per batch are undefined when
        nothing is assigned, never 0, and no grade, pass bar, or
        typical batch size is set by the program."""
        labeler = self.store.get_labeler(labeler_id)
        if not labeler:
            return None
        report = labeler_report(self.store.assignments_for_labeler(labeler_id))
        median_text = median_assignments_per_batch_text(
            report["median_assignments_per_batch"]
        )

        def share_text(share: float | None) -> str:
            if share is None:
                return "undefined (nothing assigned yet)"
            return f"{share * 100:.1f}%"

        if labeler.get("status") == "left":
            standing = (
                f"left {esc(labeler['left_at'])}: "
                f"{esc(labeler['left_reason'])} "
                f"(recorded by {esc(labeler['left_by'])})"
            )
        else:
            standing = "active"
        batch_rows = (
            "".join(
                f"<tr><td>{esc(b['batch_name'])}</td>"
                f"<td>{b['assigned']}</td><td>{b['submitted']}</td>"
                f"<td>{b['pending']}</td><td>{b['rework']}</td>"
                f"<td>{b['other']}</td>"
                f"<td>{share_text(b['share'])}</td></tr>"
                for b in report["batches"]
            )
            or '<tr><td colspan="7">No assignments yet.</td></tr>'
        )
        joined = joined_text(labeler.get("joined_date"))
        body = (
            print_head(f"Labeler report: {esc(labeler['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/labeler/{labeler_id}">Back to queue</a>
<a href="/labeler/{labeler_id}/print.csv">Labeler report (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Labeler report: {esc(labeler["name"])}</h1>
<p>Standing: {standing}; joined {esc(joined)}.
Counts are this labeler's assignments by their current status,
the same queue the labeler screen shows. Median assignments per
batch is the middle per-batch assignment count (the mean of the
two middle counts for an even number of batches), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; every batch with at least one assignment
for this labeler counts once, and no assignments means
undefined, never 0. The program sets no grade, pass bar,
ranking, or typical batch size from these numbers.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Assignments</td><td>{report["assigned"]}</td></tr>
<tr><td>Submitted</td><td>{report["submitted"]}</td></tr>
<tr><td>Pending</td><td>{report["pending"]}</td></tr>
<tr><td>Rework</td><td>{report["rework"]}</td></tr>
<tr><td>Other statuses</td><td>{report["other"]}</td></tr>
<tr><td>Open (pending + rework)</td><td>{report["open"]}</td></tr>
<tr><td>Submitted share</td><td>{share_text(report["share"])}</td></tr>
<tr><td>Median assignments per batch</td><td>{median_text}</td></tr>
</table>
<h2>Assignments per batch</h2>
<table><tr><th>Batch</th><th>Assigned</th><th>Submitted</th>
<th>Pending</th><th>Rework</th><th>Other</th>
<th>Submitted share</th></tr>{batch_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode("utf-8")
