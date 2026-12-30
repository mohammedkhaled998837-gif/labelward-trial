"""Printable item-note decisions register sheet and CSV.

Both read the same item_note / item_note_answered /
item_note_reopened / item_note_withdrawn / item_note_restored
events the store writes on the Item questions screen, newest
first, so the paper register cannot disagree with the screen; the
item questions sheet shows current standing only, and reopening
clears the answer while restoring clears the withdrawn fields, so
past decisions otherwise vanish from every screen.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_event_csv

_DECISION3950 = {
    "item_note": "written",
    "item_note_answered": "answered",
    "item_note_reopened": "reopened",
    "item_note_withdrawn": "withdrawn",
    "item_note_restored": "restored",
}


def median_item_note_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded item-note decision count per actor named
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


def median_item_note_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_item_note_decisions_per_actor(entries))


class ItemNoteDecisionsPrintStore(Protocol):
    def list_item_note_decision_events(self) -> list[EventRow]: ...


class ItemNoteDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ItemNoteDecisionsPrintStore: ...

    def _item_note_decisions_register3950(self) -> list[EventRow]:
        return self.store.list_item_note_decision_events()

    def item_note_decisions_print_page(self) -> bytes:
        """Every item note written, answered, reopened, withdrawn,
        and restored as a clean printed sheet, newest first; no
        form. Printing it writes, answers, and restores nothing."""
        decisions = self._item_note_decisions_register3950()
        counts = {
            kind: sum(1 for e in decisions if e["kind"] == kind)
            for kind in _DECISION3950
        }
        rows = (
            "".join(
                f"<tr><td>{esc(_DECISION3950.get(e['kind'], e['kind']))}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in decisions
            )
            or '<tr><td colspan="4">No item note has been written, '
            "answered, reopened, withdrawn, or restored yet.</td></tr>"
        )
        body = (
            print_head("Printable item-note decisions", "56rem")
            + f"""<p class="no-print"><a href="/item-notes">Back to Item questions</a>
<a href="/item-notes/decisions.csv">Download item-note decisions
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable item-note decisions</h1>
<p>Decisions {len(decisions)}: written {counts["item_note"]} ·
answered {counts["item_note_answered"]} ·
reopened {counts["item_note_reopened"]} ·
withdrawn {counts["item_note_withdrawn"]} ·
restored {counts["item_note_restored"]}.
Median item-note decisions per actor: \
{median_item_note_decisions_per_actor_text(decisions)}
(the middle recorded written/answered/reopened/withdrawn/restored
decision count per actor named in this register, each such actor
weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical
decision count imposed).
Every item note written, answered, reopened, withdrawn, and
restored stays on record here, newest first, read now. Printing
it writes, answers, and restores nothing.</p>
<table><tr><th>Decision</th><th>Note (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def item_note_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._item_note_decisions_register3950()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3950.get(kind, kind),
            extra_column=(
                "median_item_note_decisions_per_actor",
                median_item_note_decisions_per_actor_text(entries),
            ),
        )
