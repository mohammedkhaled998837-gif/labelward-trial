"""Printable review verdicts register sheet and CSV (batch screen).

Both read the same batch row and the same review_verdict events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen;
the sample sheets show current verdicts only, and a verdict
later cleared or overwritten otherwise sits inside the whole
event log.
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


def median_review_verdicts_per_actor(
    verdicts: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded review verdict count per named actor in
    this batch: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even
    actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A verdict with no
    recorded actor stays outside rather than being invented as
    a named actor, and an actor with no recorded verdict is not
    invented as a zero; with no named actor at all the median
    is undefined, never 0. No typical verdict count is
    invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in verdicts
            if isinstance((actor := event.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_review_verdicts_per_actor_text(
    verdicts: Iterable[Mapping[str, object]],
) -> str:
    median = median_review_verdicts_per_actor(verdicts)
    return "undefined" if median is None else f"{float(median):.2f}"


class ReviewVerdictsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _review_verdicts_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("review_verdict",))

    def review_verdicts_print_page(self, batch_id: int) -> bytes | None:
        """The batch's recorded review verdicts as a clean printed
        sheet: every verdict newest first with its detail as
        recorded; no form. Printing it records nothing."""
        register = self._review_verdicts_register(batch_id)
        if register is None:
            return None
        batch, verdicts = register
        return batch_event_print_page(
            batch_id,
            batch,
            verdicts,
            title="Printable review verdicts",
            back_path="",
            back_label="Back to batch",
            csv_slug="review-verdicts",
            csv_label="Download review\nverdicts as CSV",
            empty_text="No review verdict has been recorded in this batch.",
            archived_tail="its review verdicts print as recorded",
            intro_lead="Review verdicts",
            intro=f"""Median review verdicts per actor: \
{median_review_verdicts_per_actor_text(verdicts)} (the middle
recorded review verdict count per named actor in this batch,
each such actor weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical verdict count imposed). A verdict later
cleared or overwritten stays on record here; the sample sheets
show the current verdict only. The same recorded verdicts as the
batch screen's event log, newest first, read now; printing it
records nothing.""",
            detail_header="Verdict (as recorded)",
            actor_header="Reviewed by",
        )

    def review_verdicts_csv(self, batch_id: int) -> str | None:
        """One row per recorded verdict, same rows as the sheet."""
        register = self._review_verdicts_register(batch_id)
        if register is None:
            return None
        _batch, verdicts = register
        return detail_actor_csv(
            verdicts,
            "reviewed_by",
            extra_column=(
                "median_review_verdicts_per_actor",
                median_review_verdicts_per_actor_text(verdicts),
            ),
        )
