"""Printable undone acceptances register sheet and CSV (batch screen).

Both read the same batch row and the same accept_single_undone
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; the accepted singles register lists standing acceptances
only, and an undone acceptance otherwise sits inside the whole
event log.
"""

from collections import Counter
from collections.abc import Sequence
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


def median_undone_acceptances_per_actor(
    undone: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded undone-acceptance count per actor named in
    this batch's register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). An
    undo with no recorded actor stays outside the median
    rather than being invented as a named actor, and an actor
    with no recorded undo is not invented as a zero; with no
    named actor at all the median is undefined, never 0. No
    typical undone-acceptance count is invented."""
    counts = sorted(
        Counter(
            event["actor"]
            for event in undone
            if event["actor"] and event["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_undone_acceptances_per_actor_text(
    undone: Sequence[EventRow],
) -> str:
    median = median_undone_acceptances_per_actor(undone)
    return "undefined" if median is None else f"{float(median):.2f}"


class UndoneAcceptancesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _undone_acceptances_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, {"accept_single_undone"})

    def undone_acceptances_print_page(self, batch_id: int) -> bytes | None:
        """The batch's undone single-label acceptances as a clean
        printed sheet: every undo newest first with its detail
        as recorded; no form. Printing it undoes nothing."""
        register = self._undone_acceptances_register(batch_id)
        if register is None:
            return None
        batch, undone = register
        return batch_event_print_page(
            batch_id,
            batch,
            undone,
            title="Printable undone acceptances",
            back_path="",
            back_label="Back to batch",
            csv_slug="undone-acceptances",
            csv_label="Download undone\nacceptances as CSV",
            empty_text="No acceptance has been undone in this batch.",
            archived_tail="its undone acceptances print as recorded",
            intro_lead="Undone acceptances",
            intro=f"""Undoing an
acceptance returns the task to having no final label; the label
itself stays on record.
Median undone acceptances per actor: {median_undone_acceptances_per_actor_text(undone)}
(the middle recorded undone-acceptance count per actor named in
this register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical undone-acceptance count imposed).
The same recorded undos as the batch screen's event log, newest
first, read now; printing it undoes nothing.""",
            detail_header="Undo (as recorded)",
            actor_header="Undone by",
        )

    def undone_acceptances_csv(self, batch_id: int) -> str | None:
        """One row per recorded undo, same rows as the sheet."""
        register = self._undone_acceptances_register(batch_id)
        if register is None:
            return None
        _batch, undone = register
        return detail_actor_csv(
            undone,
            "undone_by",
            extra_column=(
                "median_undone_acceptances_per_actor",
                median_undone_acceptances_per_actor_text(undone),
            ),
        )
