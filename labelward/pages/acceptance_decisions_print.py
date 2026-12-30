"""Printable acceptance decisions register sheet and CSV (batch screen).

Both read the same batch row and the same accepted_single events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen; the
accepted singles register lists standing acceptances only and the
undone register covers undos only, so an acceptance later undone
otherwise leaves no paper trace of who accepted it or why.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import TYPE_CHECKING

from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from .register_common import (
    BatchEventsStore,
    batch_event_print_page,
    batch_event_register,
    detail_actor_csv,
)


def median_acceptance_decisions_per_actor(
    decisions: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded acceptance count per named actor in this
    batch: each such actor weighted equally; the middle count,
    or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside rather than being invented as a named
    actor, and an actor with no recorded acceptance is not
    invented as a zero; with no named actor at all the median
    is undefined, never 0. No typical acceptance count is
    invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in decisions
            if isinstance((actor := event.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_acceptance_decisions_per_actor_text(
    decisions: Iterable[Mapping[str, object]],
) -> str:
    median = median_acceptance_decisions_per_actor(decisions)
    return "undefined" if median is None else f"{float(median):.2f}"


class AcceptanceDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _acceptance_decisions_register3886(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("accepted_single",))

    def acceptance_decisions_print_page(self, batch_id: int) -> bytes | None:
        """The batch's single-label acceptance decisions as a clean
        printed sheet: every decision newest first with its detail
        as recorded, including one later undone; no form. Printing
        it accepts and undoes nothing."""
        register = self._acceptance_decisions_register3886(batch_id)
        if register is None:
            return None
        batch, decisions = register
        return batch_event_print_page(
            batch_id,
            batch,
            decisions,
            title="Printable acceptance decisions",
            back_path="",
            back_label="Back to batch",
            csv_slug="acceptance-decisions",
            csv_label="Download acceptance\ndecisions as CSV",
            empty_text="No single label has been accepted in this batch.",
            archived_tail="its acceptance decisions print as recorded",
            intro_lead="Acceptance decisions",
            intro=f"""Median acceptance decisions per actor: \
{median_acceptance_decisions_per_actor_text(decisions)} (the middle
recorded acceptance count per named actor in this batch, each such
actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical acceptance count imposed). Every recorded
decision to accept a single label as final, newest first, including
one later undone; the accepted singles register lists the standing
ones only. The same recorded decisions as the batch screen's event
log, read now; printing it accepts and undoes nothing.""",
            detail_header="Decision (as recorded)",
            actor_header="Accepted by",
        )

    def acceptance_decisions_csv(self, batch_id: int) -> str | None:
        """One row per recorded decision, same rows as the sheet."""
        register = self._acceptance_decisions_register3886(batch_id)
        if register is None:
            return None
        _batch, decisions = register
        return detail_actor_csv(
            decisions,
            "accepted_by",
            extra_column=(
                "median_acceptance_decisions_per_actor",
                median_acceptance_decisions_per_actor_text(decisions),
            ),
        )
