"""Printable project history register (Projects screen).

Both read the same store.project_history rows as the Projects
screen, so the paper change register cannot disagree with the
screen; the printable projects sheet lists current projects
with the history appended as text, and the projects CSV
carries current projects only, not this register as rows.
"""

import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_per_name
from ..store_common import _csv_cell
from ..store_projects_types import ProjectHistoryRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head

ACTIONS = (
    "create",
    "rename",
    "merge",
    "unmerge",
    "withdraw",
    "restore",
    "assign-batch",
)


def median_project_history_entries_per_actor(
    entries: Sequence[ProjectHistoryRow],
) -> Fraction | None:
    """Median recorded project history entry count per actor
    named in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An entry with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    entry is not invented as a zero; with no named actor at all
    the median is undefined, never 0. No typical entry count is
    imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_project_history_entries_per_actor_text(
    entries: Sequence[ProjectHistoryRow],
) -> str:
    return median_count_text(median_project_history_entries_per_actor(entries))


class ProjectHistoryPrintStore(Protocol):
    def project_history(self) -> list[ProjectHistoryRow]: ...


class ProjectHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ProjectHistoryPrintStore: ...

    def project_history_print_page(self) -> bytes:
        """The project change register as a clean printed sheet:
        every recorded change in order, no form."""
        entries = self.store.project_history()
        counts = ", ".join(
            f"{action} {sum(1 for e in entries if e['action'] == action)}"
            for action in ACTIONS
        )
        other = sorted({e["action"] for e in entries} - set(ACTIONS))
        if other:
            counts += ", " + ", ".join(
                f"{action} {sum(1 for e in entries if e['action'] == action)}"
                for action in other
            )
        rows = (
            "".join(
                f"<tr><td>{esc(e['created_at'])}</td>"
                f"<td>{esc(e['action'])}</td>"
                f'<td dir="auto">{esc(e["old_value"] or "")}</td>'
                f'<td dir="auto">{esc(e["new_value"] or "")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "")}</td>'
                f'<td dir="auto">{esc(e["reason"] or "")}</td>'
                f"<td>{e['project_id'] if e['project_id'] is not None else ''}</td>"
                f"<td>{e['batch_id'] if e['batch_id'] is not None else ''}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="8">No project changes yet.</td></tr>'
        )
        median_text = median_project_history_entries_per_actor_text(entries)
        body = (
            print_head("Printable project history", "56rem")
            + f"""<p class="no-print"><a href="/projects">Back to projects</a>
<a href="/projects/history.csv">Download project history as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable project history</h1>
<p>Entries {len(entries)} ({esc(counts)}).
Median project history entries per actor: {median_text}
(the middle recorded project history entry count per actor named
in this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical entry count
imposed). The same register as
the Projects screen, read now, oldest first; printing it changes
no project, and every change keeps its old and new value, who
did it, and the written reason as recorded.</p>
<table><tr><th>When</th><th>Action</th><th>Old</th><th>New</th>
<th>By</th><th>Reason</th><th>Project</th><th>Batch</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def project_history_csv(self) -> str:
        """One row per recorded project change, same rows as
        the sheet."""
        entries = self.store.project_history()
        median_text = median_project_history_entries_per_actor_text(entries)
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "id",
                "project_id",
                "batch_id",
                "action",
                "old_value",
                "new_value",
                "actor",
                "reason",
                "created_at",
                "median_project_history_entries_per_actor",
            ]
        )
        for e in entries:
            writer.writerow(
                [
                    e["id"],
                    e["project_id"] if e["project_id"] is not None else "",
                    e["batch_id"] if e["batch_id"] is not None else "",
                    _csv_cell(e["action"]),
                    _csv_cell(e["old_value"] or ""),
                    _csv_cell(e["new_value"] or ""),
                    _csv_cell(e["actor"] or ""),
                    _csv_cell(e["reason"] or ""),
                    _csv_cell(e["created_at"]),
                    median_text,
                ]
            )
        return out.getvalue()
