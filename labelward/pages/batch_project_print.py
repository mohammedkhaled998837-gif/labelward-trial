"""Printable batch project sheet and CSV (batch screen).

Both read the same batch project and the same project-history
rows for this batch that the batch screen's Project section and
the Projects history register show, so the paper sheet cannot
disagree with the screen; the batch summary sheet carries the
current project name only, and the project history register is
every project, not this batch's own assignment record.
"""

import csv
import io
from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_projects_types import ProjectHistoryRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_banner


def median_batch_project_changes_per_actor(
    changes: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded project-change count per named actor for
    one batch: the middle actor count, or the mean of the two
    middle counts for an even number of actors, each named actor
    weighted equally and the result an exact fraction
    (NIST/SEMATECH e-Handbook 1.3.5.1). A change with no recorded
    actor, or a blank one, stays outside rather than being
    invented as a named actor; an actor with no recorded change
    on this batch is not invented as a zero; with no named actor
    at all it is undefined, never 0, and no typical change count
    is set."""
    counts: dict[str, int] = {}
    for change in changes:
        actor = str(change.get("actor") or "").strip()
        if actor:
            counts[actor] = counts.get(actor, 0) + 1
    if not counts:
        return None
    ordered = sorted(counts.values())
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Fraction(ordered[middle])
    return Fraction(ordered[middle - 1] + ordered[middle], 2)


def _median_text(changes: Iterable[Mapping[str, object]]) -> str:
    median = median_batch_project_changes_per_actor(changes)
    if median is None:
        return "undefined"
    if median.denominator == 1:
        return f"{median.numerator}.00"
    return f"{median.numerator // 2}.50"


class BatchProjectPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def project_history(self) -> list[ProjectHistoryRow]: ...


class BatchProjectPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchProjectPrintStore: ...

    def _batch_project_changes(self, batch_id: int) -> list[ProjectHistoryRow]:
        rows = [
            row for row in self.store.project_history() if row["batch_id"] == batch_id
        ]
        return list(reversed(rows))

    def batch_project_print_page(self, batch_id: int) -> bytes | None:
        """The batch's project as a clean printed sheet: current
        project and every recorded change for this batch, newest
        first, no form. Printing it changes no project."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        changes = self._batch_project_changes(batch_id)
        median_text = _median_text(changes)
        current = batch["project_name"] or "Unassigned (No project)"
        change_rows = (
            "".join(
                f"<tr><td>{esc(change['action'])}</td>"
                f'<td dir="auto">{esc(change["old_value"] or "")}</td>'
                f'<td dir="auto">{esc(change["new_value"] or "")}</td>'
                f'<td dir="auto">{esc(change["actor"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(change["reason"] or "")}</td>'
                f"<td>{esc(change['created_at'])}</td></tr>"
                for change in changes
            )
            or '<tr><td colspan="6">No project changes for this batch yet.</td></tr>'
        )
        archived = archived_banner(
            batch["archived_at"], batch["archived_by"], "its project prints as recorded"
        )
        body = (
            print_head(f"Printable batch project — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/project.csv">Download batch project as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch project — {esc(batch["name"])}</h1>
{archived}<p>Current project: {esc(current)}.
Changes {len(changes)}.
Median project changes per actor for this batch: {median_text}
— the middle recorded project-change count per actor named on
this batch, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a change with no recorded actor stays
outside, an actor with no recorded change here is not invented
as a zero, and with no named actor at all it is undefined,
never 0.
The same project and recorded changes as the batch screen, read
now; printing it assigns nothing, and a batch with no project is
named Unassigned, never left blank.</p>
<h2>Changes, newest first</h2>
<table><tr><th>Change</th><th>From</th><th>To</th><th>By</th>
<th>Reason</th><th>When</th></tr>{change_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def batch_project_csv(self, batch_id: int) -> str | None:
        """Current project row, then changes newest first, same
        rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        changes = self._batch_project_changes(batch_id)
        median_text = _median_text(changes)
        writer.writerow(
            [
                "row",
                "action",
                "from",
                "to",
                "by",
                "reason",
                "when",
                "median_batch_project_changes_per_actor",
            ]
        )
        writer.writerow(
            [
                "current",
                "",
                "",
                _csv_cell(batch["project_name"] or "Unassigned"),
                "",
                "",
                "",
                median_text,
            ]
        )
        for change in changes:
            writer.writerow(
                [
                    "change",
                    change["action"],
                    _csv_cell(change["old_value"] or ""),
                    _csv_cell(change["new_value"] or ""),
                    _csv_cell(change["actor"] or ""),
                    _csv_cell(change["reason"] or ""),
                    change["created_at"],
                    median_text,
                ]
            )
        return out.getvalue()
