"""Printable adjudications register sheet and CSV (batch screen).

Both read the same batch row and the same adjudicated events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen;
the undone-adjudications sheet covers undos, and who decided
each final and why otherwise sits inside the whole event log.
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


def median_adjudications_per_actor(
    decisions: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded adjudication count per actor named in
    this batch's register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median
    rather than being invented as a named actor, and an actor
    with no recorded adjudication is not invented as a zero;
    with no named actor at all the median is undefined, never
    0. No typical adjudication count is invented."""
    counts = sorted(
        Counter(
            d["actor"] for d in decisions if d["actor"] and d["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_adjudications_per_actor_text(
    decisions: Sequence[EventRow],
) -> str:
    median = median_adjudications_per_actor(decisions)
    return "undefined" if median is None else f"{float(median):.2f}"


class AdjudicationsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _adjudications_register3883(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("adjudicated",))

    def adjudications_print_page(self, batch_id: int) -> bytes | None:
        """The batch's adjudications as a clean printed sheet:
        every decision newest first with its detail as recorded;
        no form. Printing it adjudicates nothing."""
        register = self._adjudications_register3883(batch_id)
        if register is None:
            return None
        batch, decided = register
        return batch_event_print_page(
            batch_id,
            batch,
            decided,
            title="Printable adjudications",
            back_path="",
            back_label="Back to batch",
            csv_slug="adjudications",
            csv_label="Download\nadjudications as CSV",
            empty_text="No task has been adjudicated in this batch.",
            archived_tail="its adjudications print as recorded",
            intro_lead="Adjudications",
            intro=f"""Each decision keeps
the final and its reason on record here, and a changed decision
names the previous final it replaced.
Median adjudications per actor: {median_adjudications_per_actor_text(decided)}
(the middle recorded adjudication count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical adjudication count imposed).
The same recorded decisions as the batch screen's event log,
newest first, read now; printing it adjudicates nothing.""",
            detail_header="Decision (as recorded)",
            actor_header="Adjudicated by",
        )

    def adjudications_csv(self, batch_id: int) -> str | None:
        """One row per recorded decision, same rows as the sheet."""
        register = self._adjudications_register3883(batch_id)
        if register is None:
            return None
        _batch, decided = register
        return detail_actor_csv(
            decided,
            "adjudicated_by",
            extra_column=(
                "median_adjudications_per_actor",
                median_adjudications_per_actor_text(decided),
            ),
        )
