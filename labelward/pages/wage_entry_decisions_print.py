"""Printable wage entry decisions register sheet and CSV.

Both read the same wage_entry_added / wage_entry_corrected /
wage_entry_cancelled / wage_entry_restored events the store writes
when an entry is added, corrected, cancelled or restored on the
Hours and pay screen, newest first across every statement, so the
paper register cannot disagree with the screen; the statement
shows standing entries only and restoring clears the cancelled
fields, so past decisions otherwise sit inside the global event
log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import decision_event_csv, four_kind_decision_print_page

_DECISION3914 = {
    "wage_entry_added": "added",
    "wage_entry_corrected": "corrected",
    "wage_entry_cancelled": "cancelled",
    "wage_entry_restored": "restored",
}


def median_wage_entry_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded wage entry decision count per actor named
    in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A decision with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_wage_entry_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_wage_entry_decisions_per_actor(entries))


class WageEntryDecisionsPrintStore(Protocol):
    def list_wage_entry_events(self) -> list[EventRow]: ...


class WageEntryDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> WageEntryDecisionsPrintStore: ...

    def _wage_entry_decisions3914(self) -> list[EventRow]:
        return self.store.list_wage_entry_events()

    def wage_entry_decisions_print_page(self) -> bytes:
        """Every added/corrected/cancelled/restored wage entry as a
        clean printed sheet, newest first; no form. Printing it
        adds, corrects, cancels and restores nothing."""
        decisions = self._wage_entry_decisions3914()
        median_text = median_wage_entry_decisions_per_actor_text(decisions)
        return four_kind_decision_print_page(
            decisions,
            kinds=(
                "wage_entry_added",
                "wage_entry_corrected",
                "wage_entry_cancelled",
                "wage_entry_restored",
            ),
            action=lambda e: _DECISION3914.get(e["kind"], e["kind"]),
            empty_row=(
                '<tr><td colspan="4">No wage entry has been '
                "added, corrected, cancelled or restored yet.</td></tr>"
            ),
            title="Printable wage entry decisions",
            nav_block="""<p class="no-print"><a href="/wages">Back to Hours and pay</a>
<a href="/wages/entry-decisions.csv">Download wage entry
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable wage entry decisions</h1>
<p>Decisions """,
            count_segments=(
                ": added ",
                "\n· corrected ",
                "\n· cancelled ",
                "\n· restored ",
            ),
            tail=f""".
Median wage entry decisions per actor: {median_text}
(the middle recorded wage entry
added/corrected/cancelled/restored decision count per actor
named in this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Restoring an entry
clears its cancelled fields on the statement; every decision
stays on record here, newest first, read now. Printing it adds,
corrects, cancels and restores nothing.</p>
<table><tr><th>Decision</th><th>Entry (as recorded)</th>
<th>By</th><th>When</th></tr>""",
        )

    def wage_entry_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._wage_entry_decisions3914()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3914.get(kind, kind),
            extra_column=(
                "median_wage_entry_decisions_per_actor",
                median_wage_entry_decisions_per_actor_text(entries),
            ),
        )
