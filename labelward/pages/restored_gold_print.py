"""Printable restored gold tasks register sheet and CSV (gold screen).

Both read the same batch row and the same gold_restored events the
batch screen's event log carries (the whole log, newest first), so
the paper register cannot disagree with the screen; a restored gold
task otherwise shows as active in the gold tasks register with no
trace of the restore.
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


def median_restored_gold_per_actor(
    restored: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded gold-task restore count per named actor in
    this batch: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A restore with no recorded
    actor stays outside rather than being invented as a named
    actor, and an actor with no recorded restore is not invented
    as a zero; with no named actor at all the median is
    undefined, never 0. No typical restore count is invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in restored
            if isinstance((actor := event.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_restored_gold_per_actor_text(
    restored: Iterable[Mapping[str, object]],
) -> str:
    median = median_restored_gold_per_actor(restored)
    return "undefined" if median is None else f"{float(median):.2f}"


class RestoredGoldPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _restored_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("gold_restored",))

    def restored_gold_print_page(self, batch_id: int) -> bytes | None:
        """The batch's restored gold tasks as a clean printed sheet:
        every restore newest first with its detail as recorded; no
        form. Printing it restores nothing."""
        register = self._restored_register(batch_id)
        if register is None:
            return None
        batch, restored = register
        return batch_event_print_page(
            batch_id,
            batch,
            restored,
            title="Printable restored gold tasks",
            back_path="/gold",
            back_label="Back to gold tasks",
            csv_slug="restored-gold",
            csv_label="Download restored\ngold tasks as CSV",
            empty_text="No gold task has been restored in this batch.",
            archived_tail="its restored gold tasks print as recorded",
            intro_lead="Restored gold tasks",
            intro=f"""Median restored gold tasks per actor: \
{median_restored_gold_per_actor_text(restored)} (the middle
recorded gold-task restore count per named actor in this batch,
each such actor weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical restore count imposed). A restored gold
task scores again with the answers already given. The same
recorded restores as the batch screen's event log, newest first,
read now; printing it restores nothing.""",
            detail_header="Restore (as recorded)",
            actor_header="Restored by",
        )

    def restored_gold_csv(self, batch_id: int) -> str | None:
        """One row per recorded restore, same rows as the sheet."""
        register = self._restored_register(batch_id)
        if register is None:
            return None
        _batch, restored = register
        return detail_actor_csv(
            restored,
            "restored_by",
            extra_column=(
                "median_restored_gold_per_actor",
                median_restored_gold_per_actor_text(restored),
            ),
        )
