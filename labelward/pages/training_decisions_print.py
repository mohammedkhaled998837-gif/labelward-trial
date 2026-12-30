"""Printable training decisions register and CSV.

Both read the same training-* events the decisions recorded,
newest first, so the paper register cannot disagree with the
record. The training list shows current state only, and
reopening a session clears its cancelled/completed fields, so a
cancelled-then-reopened session otherwise leaves no paper trace
of who created, cancelled, or reopened it.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import four_kind_decision_print_page
from .register_csv import action_decision_csv


def median_training_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded training decision count per actor named in
    the register: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside the median rather than being invented as
    a named actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_training_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_training_decisions_per_actor(entries))


class TrainingDecisionsPrintStore(Protocol):
    def list_training_decision_events(self) -> list[EventRow]: ...


def _training_decisions_action3916(event: EventRow) -> str:
    return event["kind"].removeprefix("training-")


class TrainingDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> TrainingDecisionsPrintStore: ...

    def _training_decisions_register3916(self) -> list[EventRow]:
        return self.store.list_training_decision_events()

    def training_decisions_print_page(self) -> bytes:
        """Every recorded training decision as a clean printed
        sheet: each entry newest first with the session as
        recorded; no form. Printing it changes nothing."""
        entries = self._training_decisions_register3916()
        median_text = median_training_decisions_per_actor_text(entries)
        return four_kind_decision_print_page(
            entries,
            kinds=(
                "training-created",
                "training-cancelled",
                "training-reopened",
                "training-completed",
            ),
            action=_training_decisions_action3916,
            empty_row=(
                '<tr><td colspan="4">No training decision has been recorded.</td></tr>'
            ),
            title="Printable training decisions",
            nav_block="""<p class="no-print"><a href="/training">Back to training</a>
<a href="/training/decisions.csv">Download training decisions
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable training decisions</h1>
<p>Decisions """,
            count_segments=(
                ". Created ",
                ".\nCancelled ",
                ". Reopened ",
                ".\nCompleted ",
            ),
            tail=(
                f". Median training decisions per actor: {median_text}\n"
                "(the middle recorded training creation/cancellation/\n"
                "reopening/completion decision count per actor named\n"
                "in this register, each such actor weighted equally;\n"
                "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
                "count imposed). Each entry names the session as recorded;"
            )
            + """
reopening a session clears its cancellation from the list, so
this register keeps the trace. The same recorded entries as the
decisions themselves, newest first, read now; printing it
changes nothing.</p>
<table><tr><th>Action</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>""",
        )

    def training_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._training_decisions_register3916()
        return action_decision_csv(
            entries,
            "detail",
            _training_decisions_action3916,
            extra_column=(
                "median_training_decisions_per_actor",
                median_training_decisions_per_actor_text(entries),
            ),
        )
