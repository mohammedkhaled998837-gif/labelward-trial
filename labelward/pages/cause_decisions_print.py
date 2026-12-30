"""Printable pattern-cause decisions register sheet and CSV.

Both read the same pattern-cause-recorded /
pattern-cause-cleared events the store writes when a cause is
recorded or cleared on the Repeated errors screen, newest
first, so the paper register cannot disagree with the screen;
that sheet shows the standing cause only, and recording
overwrites while clearing deletes, so past decisions otherwise
sit inside the global event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import decision_event_csv, two_kind_decision_print_page

_DECISION3865 = {
    "pattern-cause-recorded": "recorded",
    "pattern-cause-cleared": "cleared",
}


def median_cause_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded pattern-cause decision count per actor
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


def median_cause_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_cause_decisions_per_actor(entries))


class CauseDecisionsPrintStore(Protocol):
    def list_pattern_cause_events(self) -> list[EventRow]: ...


class CauseDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> CauseDecisionsPrintStore: ...

    def _pattern_cause_decisions3865(self) -> list[EventRow]:
        return self.store.list_pattern_cause_events()

    def cause_decisions_print_page(self) -> bytes:
        """Every recorded/cleared pattern cause as a clean
        printed sheet, newest first; no form. Printing it
        records and clears nothing."""
        entries = self._pattern_cause_decisions3865()
        median_text = median_cause_decisions_per_actor_text(entries)
        return two_kind_decision_print_page(
            entries,
            action_labels=_DECISION3865,
            first_kind="pattern-cause-recorded",
            empty_text="No pattern cause has been recorded or cleared yet.",
            title="Printable pattern-cause decisions",
            nav_block=(
                '<a href="/errors">Back to Repeated errors</a>\n'
                '<a href="/errors/cause-decisions.csv">Download '
                "pattern-cause\ndecisions as CSV</a>"
            ),
            total_label="Decisions",
            first_label="recorded",
            second_label="cleared",
            intro=(
                f"Median pattern-cause decisions per actor: {median_text}\n"
                "(the middle recorded pattern-cause recording/clearing\n"
                "decision count per actor named in this register, each\n"
                "such actor weighted equally; NIST/SEMATECH e-Handbook\n"
                "1.3.5.1, no typical decision count imposed). Recording\n"
                "a cause replaces the pattern's standing cause and\n"
                "clearing returns it to uncategorised; every decision\n"
                "stays on record here, newest first, read now. Printing\n"
                "it records and clears nothing."
            ),
            first_header="Decision",
            detail_header="Pattern (as recorded)",
        )

    def cause_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._pattern_cause_decisions3865()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3865.get(kind, kind),
            extra_column=(
                "median_cause_decisions_per_actor",
                median_cause_decisions_per_actor_text(entries),
            ),
        )
