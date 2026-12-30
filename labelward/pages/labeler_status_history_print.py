"""Printable labeler departures and reactivations register and CSV.

Both read the same labeler_left / labeler_reactivated events
the decisions recorded, newest first, so the paper register
cannot disagree with the record. The roster shows standing
only, and reactivating a labeler clears the leaving fields on
their row, so a past departure and its reactivation otherwise
sit inside the global event log with no register.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import detail_event_print_page
from .register_csv import action_decision_csv


def median_labeler_status_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded labeler departure/reactivation decision
    count per actor named in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median rather than being invented as a named actor, and
    an actor with no recorded decision is not invented as a
    zero; with no named actor at all the median is undefined,
    never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_labeler_status_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_labeler_status_decisions_per_actor(entries))


class LabelerStatusHistoryPrintStore(Protocol):
    def list_labeler_status_events(self) -> list[EventRow]: ...


def _labeler_status_history_action(event: EventRow) -> str:
    return "left" if event["kind"] == "labeler_left" else "reactivated"


class LabelerStatusHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelerStatusHistoryPrintStore: ...

    def _labeler_status_history_register(self) -> list[EventRow]:
        return self.store.list_labeler_status_events()

    def labeler_status_history_print_page(self) -> bytes:
        """Every recorded departure and reactivation as a clean
        printed sheet: each entry newest first with its detail
        as recorded; no form. Printing it changes nothing."""
        entries = self._labeler_status_history_register()
        median_text = median_labeler_status_decisions_per_actor_text(entries)
        return detail_event_print_page(
            entries,
            title="Printable labeler departures and reactivations",
            back_path="/labelers",
            back_label="Back to labelers",
            csv_path="/labelers/status-history.csv",
            csv_label="Download labeler\ndepartures and reactivations as CSV",
            empty_text=("No labeler departure or reactivation has been recorded."),
            total_label="Departures and reactivations",
            first_kind="labeler_left",
            first_count_label="\nDepartures",
            second_count_label=" Reactivations",
            intro=(
                f"Median labeler status decisions per actor: {median_text}\n"
                "(the middle recorded labeler departure/reactivation\n"
                "decision count per actor named in this register, each\n"
                "such actor weighted equally; NIST/SEMATECH e-Handbook\n"
                "1.3.5.1, no typical decision count imposed). Each\n"
                "entry names its reason as recorded; reactivating a labeler\n"
                "clears the leaving record from the roster, so this register\n"
                "keeps the trace. The same recorded entries as the decisions\n"
                "themselves, newest first, read now; printing it changes\n"
                "nothing."
            ),
            detail_header="Detail (as recorded)",
            action=_labeler_status_history_action,
        )

    def labeler_status_history_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._labeler_status_history_register()
        return action_decision_csv(
            entries,
            "detail",
            _labeler_status_history_action,
            extra_column=(
                "median_labeler_status_decisions_per_actor",
                median_labeler_status_decisions_per_actor_text(entries),
            ),
        )
