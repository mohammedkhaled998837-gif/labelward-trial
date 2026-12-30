"""Screen page methods split from web.py; behavior unchanged."""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_periods_split import SplitRow
from ..store_projects_types import ProjectHistoryRow, ProjectRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import project_split_rows

# The real store rows these pages read, named as the screens name them.
Project = ProjectRow
ProjectHistoryEntry = ProjectHistoryRow


ProjectSplitRow = SplitRow


def median_active_projects_per_creator(
    projects: Sequence[Project],
) -> Fraction | None:
    """Median active project count per named creator: each such
    creator weighted equally; the middle count, or the mean of
    the two middle counts for an even creator count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). Merged and withdrawn projects stay
    out, so a creator with no active project is not invented
    as a zero; with no active project at all the median is
    undefined, never 0. No typical project count is imposed."""
    counts = sorted(
        Counter(
            p["created_by"].strip()
            for p in projects
            if not p["merged_into_id"] and not p["withdrawn_at"]
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_creator_text(projects: Sequence[Project]) -> str:
    median = median_active_projects_per_creator(projects)
    return "undefined" if median is None else f"{float(median):.2f}"


class ProjectsStore(Protocol):
    """The store surface the project pages use."""

    def list_projects(self) -> list[Project]: ...

    def project_history(self) -> list[ProjectHistoryEntry]: ...


class ProjectsPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> ProjectsStore: ...

    @staticmethod
    def _median_batches_per_active_project(
        projects: list[Project],
    ) -> Decimal | None:
        """Median batch count over active projects, each project
        weighted equally including one holding no batches: the
        middle count, or the mean of the two middle counts for an
        even project count (NIST/SEMATECH e-Handbook of
        Statistical Methods, 1.3.5.1 Measures of Location).
        Merged and withdrawn projects stay out; with no active
        project the median is undefined, never 0. No typical
        project size is invented."""
        counts = sorted(
            p["batch_count"]
            for p in projects
            if not p["merged_into_id"] and not p["withdrawn_at"]
        )
        if not counts:
            return None
        middle = len(counts) // 2
        if len(counts) % 2:
            return Decimal(counts[middle])
        return Decimal(counts[middle - 1] + counts[middle]) / 2

    @classmethod
    def _median_batches_text(cls, projects: list[Project]) -> str:
        median = cls._median_batches_per_active_project(projects)
        return "undefined" if median is None else f"{median:.2f}"

    @staticmethod
    def _median_history_entries_per_active_project(
        projects: list[Project],
        history: list[ProjectHistoryEntry],
    ) -> Decimal | None:
        """Median recorded history entries per active project, each
        project weighted equally: the middle entry count, or the
        mean of the two middle counts for an even project count
        (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
        Measures of Location). Counts read the same history rows
        the screen lists; merged and withdrawn projects stay out,
        and with no active project the median is undefined, never
        0. No typical number of changes is invented."""
        entries: dict[int, int] = {}
        for entry in history:
            if entry["project_id"] is not None:
                entries[entry["project_id"]] = entries.get(entry["project_id"], 0) + 1
        counts = sorted(
            entries.get(p["id"], 0)
            for p in projects
            if not p["merged_into_id"] and not p["withdrawn_at"]
        )
        if not counts:
            return None
        middle = len(counts) // 2
        if len(counts) % 2:
            return Decimal(counts[middle])
        return Decimal(counts[middle - 1] + counts[middle]) / 2

    @classmethod
    def _median_history_text(
        cls, projects: list[Project], history: list[ProjectHistoryEntry]
    ) -> str:
        median = cls._median_history_entries_per_active_project(projects, history)
        return "undefined" if median is None else f"{median:.2f}"

    def _project_split_html(self, split: list[SplitRow] | None) -> str:
        rows = project_split_rows(split or [])
        return (
            "<h2>Projects</h2><p>Project grouping is your named "
            "answer at import; No project counts as Unassigned. "
            "Rows plus Unassigned sum to Total exactly. "
            "Detection delivered is a count, never pooled into "
            "agreement.</p>"
            "<table><tr><th>Project</th><th>Imported</th>"
            "<th>Delivered</th><th>Excluded</th><th>Unlabeled</th>"
            "<th>Detection delivered</th>"
            "<th>Classification finals</th><th>Final labels</th>"
            "<th>Agreed original</th></tr>" + rows + "</table>"
        )

    def _project_choices_html(self) -> str:
        choices = (
            '<label><input type="radio" name="project_answer" '
            'value="none"> No project (counted as Unassigned)</label> '
        )
        for project in self.store.list_projects():
            if project["merged_into_id"] or project["withdrawn_at"]:
                continue
            choices += (
                f'<label><input type="radio" name="project_answer" '
                f'value="existing:{project["id"]}"> '
                f"{esc(project['name'])}</label> "
            )
        choices += (
            '<label><input type="radio" name="project_answer" '
            'value="new"> New project</label> '
            "<label>New project name "
            '<input name="project_new_name"></label> '
            "<label>Project answered by "
            '<input name="project_actor"></label>'
        )
        return choices

    def projects_page(
        self, message: str | None = None, error: str | None = None
    ) -> bytes:
        rows = ""
        median_text = self._median_batches_text(self.store.list_projects())
        median_history_text = self._median_history_text(
            self.store.list_projects(), self.store.project_history()
        )
        median_creator_text = _median_creator_text(self.store.list_projects())
        active = [
            p
            for p in self.store.list_projects()
            if not p["merged_into_id"] and not p["withdrawn_at"]
        ]
        for project in self.store.list_projects():
            state = (
                "merged into " + esc(project["merged_into_name"])
                if project["merged_into_id"]
                else "withdrawn: " + esc(project["withdraw_reason"])
                if project["withdrawn_at"]
                else "active"
            )
            actions = ""
            if not project["merged_into_id"] and not project["withdrawn_at"]:
                targets = "".join(
                    f'<option value="{t["id"]}">{esc(t["name"])}</option>'
                    for t in active
                    if t["id"] != project["id"]
                )
                actions += self.form(
                    f"/projects/{project['id']}/rename",
                    '<label>New name <input name="name" required>'
                    "</label> <label>Renamed by "
                    '<input name="actor" required></label> '
                    '<label>Reason <input name="reason"></label>',
                    "Rename (history kept)",
                )
                if targets:
                    actions += self.form(
                        f"/projects/{project['id']}/merge",
                        f'<label>Merge into <select name="into_id">'
                        f"{targets}</select></label> "
                        '<label>Merged by <input name="actor" '
                        "required></label> <label>Reason "
                        '<input name="reason" required></label>',
                        "Merge (batches move; unmerge undoes it)",
                    )
                actions += self.form(
                    f"/projects/{project['id']}/withdraw",
                    '<label>Withdrawn by <input name="actor" '
                    "required></label> <label>Reason "
                    '<input name="reason" required></label>',
                    "Withdraw (only with no batches)",
                )
            if project["merged_into_id"]:
                actions += self.form(
                    f"/projects/{project['id']}/unmerge",
                    '<label>Unmerged by <input name="actor" '
                    "required></label> <label>Reason "
                    '<input name="reason" required></label>',
                    "Unmerge (batches move back)",
                )
            if project["withdrawn_at"]:
                actions += self.form(
                    f"/projects/{project['id']}/restore",
                    '<label>Restored by <input name="actor" '
                    "required></label> <label>Reason "
                    '<input name="reason" required></label>',
                    "Restore project",
                )
            rows += (
                f"<tr><td>{esc(project['name'])}</td>"
                f"<td>{state}</td>"
                f"<td>{project['batch_count']}</td>"
                f"<td>{actions}</td></tr>"
            )
        history = "".join(
            f"<li>{esc(h['created_at'])} {esc(h['action'])}: "
            f"{esc(h['old_value'] or '')} -&gt; "
            f"{esc(h['new_value'] or '')} by {esc(h['actor'] or '')}"
            + (f" — {esc(h['reason'])}" if h["reason"] else "")
            + "</li>"
            for h in self.store.project_history()
        )
        body = f"""
        <p>Projects group batches for month, quarter, and year
        reports. The grouping is your named answer at import;
        No project counts as Unassigned, and nothing is
        preselected. A project with batches cannot be withdrawn
        or deleted; merge and rename keep their history and can
        be undone from this screen.
        <a href="/projects.csv">Projects CSV</a>, or open the
        <a href="/projects/print">Printable projects sheet</a>.
        Median batches per active project {median_text}: the
        middle batch count over active projects (mean of the two
        middle counts for an even count), each active project
        weighted equally, after the NIST/SEMATECH e-Handbook of
        Statistical Methods, 1.3.5.1 Measures of Location.
        Merged and withdrawn projects stay out; with no active
        project it is undefined, never 0, and no typical project
        size is set for you.
        Median history entries per active project {median_history_text}:
        the middle recorded-history entry count over active
        projects (mean of the two middle counts for an even
        count), each active project weighted
        equally, after the same NIST/SEMATECH 1.3.5.1 definition;
        merged and withdrawn projects stay out, with no active
        project it is undefined, never 0, and no typical number
        of changes is set for you.
        Median active projects per creator {median_creator_text}:
        the middle active project count per named creator (mean
        of the two middle counts for an even count), each such
        creator weighted equally, after the same NIST/SEMATECH
        1.3.5.1 definition; merged and withdrawn projects stay
        out, with no active project it is undefined, never 0,
        and no typical project count is set for you.</p>
        <h2>New project</h2>
        {
            self.form(
                "/projects/create",
                '<label>Name <input name="name" required></label> '
                '<label>Created by <input name="actor" required>'
                "</label>",
                "Create project",
            )
        }
        <h2>Projects</h2>
        <table><tr><th>Name</th><th>State</th><th>Batches</th>
        <th>Actions</th></tr>
        {rows or '<tr><td colspan="4">No projects yet.</td></tr>'}
        </table>
        <h2>History</h2>
        <p><a href="/projects/history/print">Printable project
        history</a> ·
        <a href="/projects/history.csv">Project history (CSV)</a></p>
        <ul>{history or "<li>No project changes yet.</li>"}</ul>
        """
        return self.page("Projects", body, message, error)

    def _project_state(self, project: Project) -> tuple[str, str]:
        if project["merged_into_id"]:
            return "merged", "merged into " + str(project["merged_into_name"])
        if project["withdrawn_at"]:
            return "withdrawn", "withdrawn: " + str(project["withdraw_reason"])
        return "active", ""

    def projects_csv(self) -> bytes:
        """The projects as CSV: same rows as the screen and sheet."""
        out = io.StringIO()
        writer = csv.writer(out)
        projects = self.store.list_projects()
        median = self._median_batches_per_active_project(projects)
        median_history = self._median_history_entries_per_active_project(
            projects, self.store.project_history()
        )
        writer.writerow(
            [
                "project",
                "state",
                "batches",
                "detail",
                "median_batches_per_active_project",
                "median_history_entries_per_active_project",
                "median_active_projects_per_creator",
            ]
        )
        median_creator = median_active_projects_per_creator(projects)
        for project in projects:
            state, detail = self._project_state(project)
            writer.writerow(
                [
                    _csv_cell(project["name"]),
                    state,
                    project["batch_count"],
                    _csv_cell(detail),
                    "" if median is None else f"{median:.2f}",
                    "" if median_history is None else f"{median_history:.2f}",
                    "" if median_creator is None else f"{float(median_creator):.2f}",
                ]
            )
        return out.getvalue().encode()

    def projects_print_page(self) -> bytes:
        """The projects as a clean printed sheet: the same list and
        history as the screen, no form or navigation. Merged and
        withdrawn projects are named with their reason."""
        projects = self.store.list_projects()
        states = [self._project_state(p) for p in projects]
        active = sum(1 for state, _ in states if state == "active")
        merged = sum(1 for state, _ in states if state == "merged")
        withdrawn = sum(1 for state, _ in states if state == "withdrawn")
        batches = sum(p["batch_count"] for p in projects)
        median_text = self._median_batches_text(projects)
        median_history_text = self._median_history_text(
            projects, self.store.project_history()
        )
        median_creator_text = _median_creator_text(projects)
        rows = "".join(
            f"<tr><td>{esc(p['name'])}</td><td>{esc(detail or state)}</td>"
            f"<td>{p['batch_count']}</td></tr>"
            for p, (state, detail) in zip(projects, states, strict=True)
        )
        if not rows:
            rows = '<tr><td colspan="3">No projects yet.</td></tr>'
        history = "".join(
            f"<li>{esc(h['created_at'])} {esc(h['action'])}: "
            f"{esc(h['old_value'] or '')} -&gt; "
            f"{esc(h['new_value'] or '')} by {esc(h['actor'] or '')}"
            + (f" — {esc(h['reason'])}" if h["reason"] else "")
            + "</li>"
            for h in self.store.project_history()
        )
        body = (
            print_head("Printable projects", "56rem")
            + f"""<p class="no-print"><a href="/projects">Back to projects</a>
<a href="/projects.csv">Projects CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable projects</h1>
<p>Projects group batches for month, quarter, and year reports.
Merged and withdrawn projects are named with their reason.
Median batches per active project is the middle batch count
over active projects (mean of the two middle counts for an
even count), each active project weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; merged and withdrawn projects stay
out, and with no active project it is undefined, never 0.
Median history entries per active project is the middle
recorded-history entry count over active projects (mean of the
two middle counts for an even count), each active project
weighted equally, after the same NIST/SEMATECH 1.3.5.1
definition; merged and withdrawn projects stay out, and with
no active project it is undefined, never 0.
Median active projects per creator is the middle active
project count per named creator (mean of the two middle
counts for an even count), each such creator weighted
equally, after the same NIST/SEMATECH 1.3.5.1 definition;
merged and withdrawn projects stay out, and with no active
project it is undefined, never 0.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Projects {len(projects)}</td><td>Active {active}</td></tr>
<tr><td>Merged {merged}</td><td>Withdrawn {withdrawn}</td></tr>
<tr><td>Batches counted {batches}</td>
<td>Median batches per active project {median_text}</td></tr>
<tr><td>Median history entries per active project {median_history_text}</td>
<td>History entries counted {len(self.store.project_history())}</td></tr>
<tr><td>Median active projects per creator {median_creator_text}</td>
<td>Creators counted beside Active {active}</td></tr>
</table>
<h2>Projects</h2>
<table><tr><th>Name</th><th>State</th><th>Batches</th></tr>
{rows}</table>
<h2>History</h2>
<ul>{history or "<li>No project changes yet.</li>"}</ul>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
