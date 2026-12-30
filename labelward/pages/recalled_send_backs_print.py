"""Printable recalled send-backs register sheet and CSV (batch screen).

Both read the same batch row and the same rework_recalled events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen;
the quality report counts recalled send-backs but lists none,
and a recall otherwise sits inside the whole event log.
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


def median_recalled_send_backs_per_actor(
    recalled: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded recall count per named actor in this batch:
    each such actor weighted equally; the middle count, or the
    mean of the two middle counts for an even actor count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A recall with no recorded actor stays
    outside rather than being invented as a named actor, and an
    actor with no recorded recall is not invented as a zero;
    with no named actor at all the median is undefined, never 0.
    No typical recall count is invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in recalled
            if isinstance((actor := event.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_recalled_send_backs_per_actor_text(
    recalled: Iterable[Mapping[str, object]],
) -> str:
    median = median_recalled_send_backs_per_actor(recalled)
    return "undefined" if median is None else f"{float(median):.2f}"


class RecalledSendBacksPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _recalled_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("rework_recalled",))

    def recalled_send_backs_print_page(self, batch_id: int) -> bytes | None:
        """The batch's recalled send-backs as a clean printed
        sheet: every recall newest first with its detail as
        recorded; no form. Printing it recalls nothing."""
        register = self._recalled_register(batch_id)
        if register is None:
            return None
        batch, recalled = register
        return batch_event_print_page(
            batch_id,
            batch,
            recalled,
            title="Printable recalled send-backs",
            back_path="",
            back_label="Back to batch",
            csv_slug="recalled-send-backs",
            csv_label="Download recalled\nsend-backs as CSV",
            empty_text="No send-back has been recalled in this batch.",
            archived_tail="its recalled send-backs print as recorded",
            intro_lead="Recalled send-backs",
            intro=f"""Median recalled send-backs per actor: \
{median_recalled_send_backs_per_actor_text(recalled)} (the middle
recorded recall count per named actor in this batch, each such
actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical recall count imposed). Recalling a
send-back returns the submitted answer to standing and keeps the
recall on record here. The same recorded recalls as the batch
screen's event log, newest first, read now; printing it recalls
nothing.""",
            detail_header="Recall (as recorded)",
            actor_header="Recalled by",
        )

    def recalled_send_backs_csv(self, batch_id: int) -> str | None:
        """One row per recorded recall, same rows as the sheet."""
        register = self._recalled_register(batch_id)
        if register is None:
            return None
        _batch, recalled = register
        return detail_actor_csv(
            recalled,
            "recalled_by",
            extra_column=(
                "median_recalled_send_backs_per_actor",
                median_recalled_send_backs_per_actor_text(recalled),
            ),
        )
