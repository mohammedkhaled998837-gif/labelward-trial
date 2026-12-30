"""Printable all-batch label-change decisions register and CSV.

Both read the same label_added / label_renamed / label_removed
events the batch screens recorded, across batches, newest first,
so the paper register cannot disagree with the record. The
per-batch label set sheet covers one batch each, so who added,
renamed, or removed each label otherwise has no one paper trace
across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_admin_labels import LabelChangeDecisionRow4030
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_csv import all_batch_decision_csv

_ACTIONS4030 = {
    "label_added": "added",
    "label_renamed": "renamed",
    "label_removed": "removed",
}


def median_label_change_decisions_per_batch(
    entries: Sequence[LabelChangeDecisionRow4030],
) -> Fraction | None:
    """Median recorded label-change decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded label-change decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_label_change_decisions_per_batch_text(
    entries: Sequence[LabelChangeDecisionRow4030],
) -> str:
    return median_count_text(median_label_change_decisions_per_batch(entries))


def median_all_label_change_decisions_per_actor(
    entries: Sequence[LabelChangeDecisionRow4030],
) -> Fraction | None:
    """Median recorded label-change decision count per named actor
    across batches in the register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median,
    with no actor invented for it; an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_label_change_decisions_per_actor_text(
    entries: Sequence[LabelChangeDecisionRow4030],
) -> str:
    return median_count_text(median_all_label_change_decisions_per_actor(entries))


class AllLabelChangeDecisionsPrintStore4030(Protocol):
    def list_label_change_decision_events4030(
        self,
    ) -> list[LabelChangeDecisionRow4030]: ...


class AllLabelChangeDecisionsPrintPagesMixin4030:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllLabelChangeDecisionsPrintStore4030: ...

    def _all_label_change_decisions_register4030(
        self,
    ) -> list[LabelChangeDecisionRow4030]:
        return self.store.list_label_change_decision_events4030()

    def all_label_change_decisions_print_page4030(self) -> bytes:
        """Every recorded label-change decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it adds, renames, and removes nothing."""
        entries = self._all_label_change_decisions_register4030()
        median_text = median_label_change_decisions_per_batch_text(entries)
        actor_median_text = median_all_label_change_decisions_per_actor_text(entries)
        added = sum(1 for e in entries if e["kind"] == "label_added")
        renamed = sum(1 for e in entries if e["kind"] == "label_renamed")
        removed = sum(1 for e in entries if e["kind"] == "label_removed")
        rows = (
            "".join(
                f"<tr><td>{esc(_ACTIONS4030[e['kind']])}</td>"
                f'<td dir="auto">{esc(e["batch_name"])}</td>'
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="5">No label-change decision has '
            "been recorded.</td></tr>"
        )
        body = (
            print_head("Printable label-change decisions", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/label-change-decisions.csv">Download label-change
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable label-change decisions</h1>
<p>Decisions {len(entries)}. Added {added}. Renamed {renamed}.
Removed {removed}. Median label-change decisions per batch: {median_text}
(the middle recorded label add/rename/remove
decision count per batch named in this register, each such
batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical decision count imposed).
Median label-change decisions per actor across batches: {actor_median_text}
(the middle recorded label add/rename/remove decision count per
named actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names
the batch as recorded now,
the recorded detail, and who decided, newest first, read now;
printing it adds, renames, and removes nothing.</p>
<table><tr><th>Action</th><th>Batch</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_label_change_decisions_csv4030(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_label_change_decisions_register4030()
        return all_batch_decision_csv(
            entries,
            _ACTIONS4030,
            extra_column=(
                "median_label_change_decisions_per_batch",
                median_label_change_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_label_change_decisions_per_actor",
                    median_all_label_change_decisions_per_actor_text(entries),
                ),
            ),
        )
