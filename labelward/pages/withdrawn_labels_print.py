"""Printable withdrawn labels register sheet and CSV (batch screen).

Both read the same batch row and the same label_withdrawn
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; a withdrawn submitted label otherwise sits inside the
whole event log, and its answer stays in history.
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


def median_withdrawn_labels_per_actor(
    withdrawn: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded withdrawal count per named actor in this
    batch: each such actor weighted equally; the middle count,
    or the mean of the two middle counts for an even actor count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A withdrawal with no recorded actor
    stays outside rather than being invented as a named actor,
    and an actor with no recorded withdrawal is not invented as
    a zero; with no named actor at all the median is undefined,
    never 0. No typical withdrawal count is invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in withdrawn
            if isinstance((actor := event.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_withdrawn_labels_per_actor_text(
    withdrawn: Iterable[Mapping[str, object]],
) -> str:
    median = median_withdrawn_labels_per_actor(withdrawn)
    return "undefined" if median is None else f"{float(median):.2f}"


class WithdrawnLabelsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _withdrawn_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("label_withdrawn",))

    def withdrawn_labels_print_page(self, batch_id: int) -> bytes | None:
        """The batch's withdrawn submitted labels as a clean printed
        sheet: every withdrawal newest first with its detail as
        recorded; no form. Printing it withdraws nothing."""
        register = self._withdrawn_register(batch_id)
        if register is None:
            return None
        batch, withdrawn = register
        return batch_event_print_page(
            batch_id,
            batch,
            withdrawn,
            title="Printable withdrawn labels",
            back_path="",
            back_label="Back to batch",
            csv_slug="withdrawn-labels",
            csv_label="Download withdrawn\nlabels as CSV",
            empty_text="No label has been withdrawn from this batch.",
            archived_tail="its withdrawn labels print as recorded",
            intro_lead="Withdrawn labels",
            intro=f"""Median withdrawn labels per actor: \
{median_withdrawn_labels_per_actor_text(withdrawn)} (the middle
recorded withdrawal count per named actor in this batch, each
such actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1,
no typical withdrawal count imposed). A withdrawn
answer stays in history and the assignment goes back to pending
or rework. The same recorded withdrawals as the batch screen's
event log, newest first, read now; printing it withdraws
nothing.""",
            detail_header="Withdrawal (as recorded)",
            actor_header="Withdrawn by",
        )

    def withdrawn_labels_csv(self, batch_id: int) -> str | None:
        """One row per recorded withdrawal, same rows as the sheet."""
        register = self._withdrawn_register(batch_id)
        if register is None:
            return None
        _batch, withdrawn = register
        return detail_actor_csv(
            withdrawn,
            "withdrawn_by",
            extra_column=(
                "median_withdrawn_labels_per_actor",
                median_withdrawn_labels_per_actor_text(withdrawn),
            ),
        )
