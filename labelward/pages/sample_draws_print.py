"""Printable sample draws register sheet and CSV (review sample).

Both read the same batch row and the same review_sample_drawn
events the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen; the
samples sheet lists the samples themselves and the cancellations
register covers cancelling and restoring only, so a cancelled
sample's draw — its declared size, seed, and confidence, and who
drew it — otherwise has no register of its own.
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


def median_sample_draws_per_actor(
    draws: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded sample draw count per actor named in this
    batch's register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A draw with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    draw is not invented as a zero; with no named actor at all
    the median is undefined, never 0. No typical draw count is
    invented."""
    counts = sorted(
        Counter(d["actor"] for d in draws if d["actor"] and d["actor"].strip()).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_sample_draws_per_actor_text(draws: Sequence[EventRow]) -> str:
    median = median_sample_draws_per_actor(draws)
    return "undefined" if median is None else f"{float(median):.2f}"


class SampleDrawsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _sample_draws_register3901(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("review_sample_drawn",))

    def sample_draws_print_page(self, batch_id: int) -> bytes | None:
        """The batch's review-sample draws as a clean printed
        sheet: every draw newest first with its declared size,
        seed, confidence, and population as recorded, including a
        sample later cancelled; no form. Printing it draws and
        cancels nothing."""
        register = self._sample_draws_register3901(batch_id)
        if register is None:
            return None
        batch, draws = register
        return batch_event_print_page(
            batch_id,
            batch,
            draws,
            title="Printable sample draws",
            back_path="/review-sample",
            back_label="Back to\nreview sample",
            csv_slug="sample-draws",
            csv_label="Download sample\ndraws as CSV",
            empty_text="No review sample has been drawn in this batch.",
            archived_tail="its sample draws print as recorded",
            intro_lead="Sample draws",
            intro=f"""Every recorded draw of a
review sample, newest first, with its declared size, seed,
confidence, and population as recorded, including a sample later
cancelled. Median sample draws per actor: {median_sample_draws_per_actor_text(draws)}
(the middle recorded sample draw count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical draw count imposed). The same
recorded draws as the batch screen's event log, read now;
printing it draws and cancels nothing.""",
            detail_header="Draw (as recorded)",
            actor_header="Drawn by",
        )

    def sample_draws_csv(self, batch_id: int) -> str | None:
        """One row per recorded draw, same rows as the sheet."""
        register = self._sample_draws_register3901(batch_id)
        if register is None:
            return None
        _batch, draws = register
        return detail_actor_csv(
            draws,
            "drawn_by",
            extra_column=(
                "median_sample_draws_per_actor",
                median_sample_draws_per_actor_text(draws),
            ),
        )
