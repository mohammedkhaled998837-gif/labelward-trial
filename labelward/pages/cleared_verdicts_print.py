"""Printable cleared review verdicts register sheet and CSV (batch screen).

Both read the same batch row and the same
review_verdict_cleared events the batch screen's event log
carries (the whole log, newest first), so the paper register
cannot disagree with the screen; the sample sheets show current
verdicts only, and a cleared verdict otherwise sits inside the
whole event log.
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


def median_cleared_verdicts_per_actor(
    cleared: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded cleared verdict count per actor named in
    this batch's register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A clear
    with no recorded actor stays outside the median rather than
    being invented as a named actor, and an actor with no
    recorded clear is not invented as a zero; with no named
    actor at all the median is undefined, never 0. No typical
    clear count is invented."""
    counts = sorted(
        Counter(
            c["actor"] for c in cleared if c["actor"] and c["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_cleared_verdicts_per_actor_text(cleared: Sequence[EventRow]) -> str:
    median = median_cleared_verdicts_per_actor(cleared)
    return "undefined" if median is None else f"{float(median):.2f}"


class ClearedVerdictsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _cleared_verdicts_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("review_verdict_cleared",))

    def cleared_verdicts_print_page(self, batch_id: int) -> bytes | None:
        """The batch's cleared review verdicts as a clean printed
        sheet: every clear newest first with its detail as
        recorded; no form. Printing it clears nothing."""
        register = self._cleared_verdicts_register(batch_id)
        if register is None:
            return None
        batch, cleared = register
        median_text = median_cleared_verdicts_per_actor_text(cleared)
        return batch_event_print_page(
            batch_id,
            batch,
            cleared,
            title="Printable cleared review verdicts",
            back_path="",
            back_label="Back to batch",
            csv_slug="cleared-verdicts",
            csv_label="Download cleared\nverdicts as CSV",
            empty_text="No review verdict has been cleared in this batch.",
            archived_tail="its cleared verdicts print as recorded",
            intro_lead="Cleared verdicts",
            intro=f"""Clearing a verdict
returns the sampled task to not reviewed; the clear itself
stays on record here. Median cleared verdicts per actor: {median_text}
(the middle recorded cleared verdict count per actor named in
this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical clear count
imposed). The same recorded clears as the batch screen's
event log, newest first, read now; printing it clears
nothing.""",
            detail_header="Clear (as recorded)",
            actor_header="Cleared by",
        )

    def cleared_verdicts_csv(self, batch_id: int) -> str | None:
        """One row per recorded clear, same rows as the sheet."""
        register = self._cleared_verdicts_register(batch_id)
        if register is None:
            return None
        _batch, cleared = register
        return detail_actor_csv(
            cleared,
            "cleared_by",
            extra_column=(
                "median_cleared_verdicts_per_actor",
                median_cleared_verdicts_per_actor_text(cleared),
            ),
        )
