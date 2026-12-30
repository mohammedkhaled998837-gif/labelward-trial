"""Printable labeler merge decisions register and CSV.

Both read the same labelers_merged / labeler_merge_undone events
the merge and undo recorded, newest first, so the paper register
cannot disagree with the record. The merges register prints each
merge's current standing, but who undid a merge lives only in the
event, so the decision trace otherwise has no paper form.
"""

import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_per_name
from ..store_admin_labelers import LabelerMergeDecisionRow3995
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head

_ACTIONS3995 = {
    "labelers_merged": "merged",
    "labeler_merge_undone": "undone",
}


def median_labeler_merge_decisions_per_actor(
    entries: Sequence[LabelerMergeDecisionRow3995],
) -> Fraction | None:
    """Median recorded labeler merge decision count per actor
    named in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A decision with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_labeler_merge_decisions_per_actor_text(
    entries: Sequence[LabelerMergeDecisionRow3995],
) -> str:
    return median_count_text(median_labeler_merge_decisions_per_actor(entries))


class LabelerMergeDecisionsPrintStore(Protocol):
    def list_labeler_merge_decision_events3995(
        self,
    ) -> list[LabelerMergeDecisionRow3995]: ...


class LabelerMergeDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelerMergeDecisionsPrintStore: ...

    def _labeler_merge_decisions_register3995(
        self,
    ) -> list[LabelerMergeDecisionRow3995]:
        return self.store.list_labeler_merge_decision_events3995()

    def labeler_merge_decisions_print_page(self) -> bytes:
        """Every recorded merge decision as a clean printed sheet:
        each entry newest first as recorded; no form. Printing it
        merges and undoes nothing."""
        entries = self._labeler_merge_decisions_register3995()
        merged = sum(1 for e in entries if e["kind"] == "labelers_merged")
        undone = sum(1 for e in entries if e["kind"] == "labeler_merge_undone")
        rows = (
            "".join(
                f"<tr><td>{esc(_ACTIONS3995[e['kind']])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="4">No labeler merge decision '
            "has been recorded.</td></tr>"
        )
        median_text = median_labeler_merge_decisions_per_actor_text(entries)
        body = (
            print_head("Printable labeler merge decisions", "56rem")
            + f"""<p class="no-print"><a href="/labelers">Back to labelers</a>
<a href="/labelers/merge-decisions.csv">Download labeler merge
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeler merge decisions</h1>
<p>Decisions {len(entries)}. Merged {merged}. Undone {undone}.
Median labeler merge decisions per actor: {median_text}
(the middle recorded merge/undo decision count per actor named
in this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Each entry names the recorded detail and who decided,
newest first, read now; printing it merges and undoes
nothing.</p>
<table><tr><th>Action</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def labeler_merge_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._labeler_merge_decisions_register3995()
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "action",
                "detail",
                "by",
                "when",
                "median_labeler_merge_decisions_per_actor",
            ]
        )
        median_text = median_labeler_merge_decisions_per_actor_text(entries)
        for entry in entries:
            writer.writerow(
                [
                    _ACTIONS3995[entry["kind"]],
                    _csv_cell(entry["detail"] or ""),
                    _csv_cell(entry["actor"] or ""),
                    entry["created_at"],
                    median_text,
                ]
            )
        return out.getvalue()
