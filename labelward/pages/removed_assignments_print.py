"""Printable removed assignments register sheet and CSV (batch screen).

Both read the same batch row and the same assignment_removed
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; the assignments register lists current assignments only,
and a removed pending assignment otherwise sits inside the whole
event log.
"""

from collections.abc import Iterable, Mapping
from decimal import Decimal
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


def median_removed_assignments_per_task(
    events: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median removal count per task with a recorded removal: the
    middle per-task count, or the mean of the two middle counts
    for an even number of such tasks (NIST/SEMATECH e-Handbook
    1.3.5.1), exact as a Fraction. Tasks with no removal are
    outside rows, not invented zeroes, a removal with no task id
    is excluded, and no removals at all is undefined, never 0;
    no typical removal count is set."""
    per_task: dict[object, int] = {}
    for event in events:
        item_id = event["item_id"]
        if item_id is None:
            continue
        per_task[item_id] = per_task.get(item_id, 0) + 1
    if not per_task:
        return None
    counts = sorted(per_task.values())
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_removed_assignments_per_task_text(
    events: Iterable[Mapping[str, object]],
) -> str:
    median = median_removed_assignments_per_task(events)
    if median is None:
        return "undefined"
    exact = Decimal(median.numerator) / Decimal(median.denominator)
    return format(exact, ".2f")


class RemovedAssignmentsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _removed_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("assignment_removed",))

    def removed_assignments_print_page(self, batch_id: int) -> bytes | None:
        """The batch's removed pending assignments as a clean
        printed sheet: every removal newest first with its detail
        as recorded; no form. Printing it removes nothing."""
        register = self._removed_register(batch_id)
        if register is None:
            return None
        batch, removed = register
        median_text = median_removed_assignments_per_task_text(removed)
        return batch_event_print_page(
            batch_id,
            batch,
            removed,
            title="Printable removed assignments",
            back_path="",
            back_label="Back to batch",
            csv_slug="removed-assignments",
            csv_label="Download removed\nassignments as CSV",
            empty_text="No assignment has been removed from this batch.",
            archived_tail="its removed assignments print as recorded",
            intro_lead="Removed assignments",
            intro=f"""Median removed assignments per task {median_text}
(the middle per-task removal count over the tasks with a
recorded removal, or the mean of the two middle counts; tasks
with no removal stay outside, and with no removals it is
undefined, never 0; median definition: NIST/SEMATECH e-Handbook
1.3.5.1). No typical removal count is set. Only a pending
assignment can be removed; submitted work stays on record. The
same recorded removals as the batch screen's event log, newest
first, read now; printing it removes nothing.""",
            detail_header="Removal (as recorded)",
            actor_header="Removed by",
        )

    def removed_assignments_csv(self, batch_id: int) -> str | None:
        """One row per recorded removal, same rows as the sheet,
        with the median as the last column on every row."""
        register = self._removed_register(batch_id)
        if register is None:
            return None
        _batch, removed = register
        median_text = median_removed_assignments_per_task_text(removed)
        return detail_actor_csv(
            removed,
            "removed_by",
            extra_column=(
                "median_removed_assignments_per_task",
                "" if median_text == "undefined" else median_text,
            ),
        )
