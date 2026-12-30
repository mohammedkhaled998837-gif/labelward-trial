"""Printable handover decisions register and CSV.

Both read the same handover_created / handover_withdrawn
events the decisions recorded, newest first, so the paper
register cannot disagree with the record. The handovers sheet
shows current state only, and restoring a handover clears its
withdrawn fields, so a withdrawn-then-restored handover
otherwise leaves no paper trace of who created or withdrew it.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import detail_event_print_page
from .register_csv import action_decision_csv


def median_handover_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded handover decision count per actor named in
    the register: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside the median rather than being invented as
    a named actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_handover_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_handover_decisions_per_actor(entries))


class HandoverDecisionsPrintStore(Protocol):
    def list_handover_decision_events(self) -> list[EventRow]: ...


def _handover_decisions_action3895(event: EventRow) -> str:
    return "created" if event["kind"] == "handover_created" else "withdrawn"


class HandoverDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> HandoverDecisionsPrintStore: ...

    def _handover_decisions_register3895(self) -> list[EventRow]:
        return self.store.list_handover_decision_events()

    def handover_decisions_print_page(self) -> bytes:
        """Every recorded handover creation and withdrawal as a
        clean printed sheet: each entry newest first with the
        shift as recorded; no form. Printing it changes
        nothing."""
        entries = self._handover_decisions_register3895()
        median_text = median_handover_decisions_per_actor_text(entries)
        return detail_event_print_page(
            entries,
            title="Printable handover decisions",
            back_path="/handover",
            back_label="Back to shift handover",
            csv_path="/handover/decisions.csv",
            csv_label="Download handover decisions\nas CSV",
            empty_text=("No handover creation or withdrawal has been recorded."),
            total_label="Decisions",
            first_kind="handover_created",
            first_count_label=" Created",
            second_count_label="\nWithdrawn",
            intro=(
                f"Median handover decisions per actor: {median_text}\n"
                "(the middle recorded handover creation/withdrawal\n"
                "decision count per actor named in this register, each\n"
                "such actor weighted equally; NIST/SEMATECH e-Handbook\n"
                "1.3.5.1, no typical decision count imposed).\n"
                "Each entry names the shift as recorded;\n"
                "restoring\n"
                "a handover clears its withdrawal from the list, so this\n"
                "register keeps the trace. The same recorded entries as the\n"
                "decisions themselves, newest first, read now; printing it\n"
                "changes nothing."
            ),
            detail_header="Shift (as recorded)",
            action=_handover_decisions_action3895,
        )

    def handover_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._handover_decisions_register3895()
        return action_decision_csv(
            entries,
            "shift",
            _handover_decisions_action3895,
            extra_column=(
                "median_handover_decisions_per_actor",
                median_handover_decisions_per_actor_text(entries),
            ),
        )
