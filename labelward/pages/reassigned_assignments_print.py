"""Printable reassigned assignments register sheet and CSV (batch screen).

Both read the same batch row and the same assignment_reassigned
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; the assignments register lists current assignments only,
and a pending assignment handed to another labeler otherwise sits
inside the whole event log.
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


def median_reassigned_assignments_per_actor(
    reassigned: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded reassignment count per actor named in this
    batch's register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A reassignment with
    no recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    reassignment is not invented as a zero; with no named actor
    at all the median is undefined, never 0. No typical
    reassignment count is invented."""
    counts = sorted(
        Counter(
            event["actor"]
            for event in reassigned
            if event["actor"] and event["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_reassigned_assignments_per_actor_text(
    reassigned: Sequence[EventRow],
) -> str:
    median = median_reassigned_assignments_per_actor(reassigned)
    return "undefined" if median is None else f"{float(median):.2f}"


class ReassignedAssignmentsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _reassigned_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("assignment_reassigned",))

    def reassigned_assignments_print_page(self, batch_id: int) -> bytes | None:
        """The batch's reassigned pending assignments as a clean
        printed sheet: every reassignment newest first with its
        detail as recorded; no form. Printing it reassigns
        nothing."""
        register = self._reassigned_register(batch_id)
        if register is None:
            return None
        batch, reassigned = register
        return batch_event_print_page(
            batch_id,
            batch,
            reassigned,
            title="Printable reassigned assignments",
            back_path="",
            back_label="Back to batch",
            csv_slug="reassigned-assignments",
            csv_label="Download\nreassigned assignments as CSV",
            empty_text="No assignment has been reassigned in this batch.",
            archived_tail="its reassigned assignments print as recorded",
            intro_lead="Reassigned assignments",
            intro=f"""Only a
pending assignment can be reassigned, and the new labeler starts
blind; submitted work stays on record.
Median reassigned assignments per actor: {
                median_reassigned_assignments_per_actor_text(reassigned)
            }
(the middle recorded reassignment count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical reassignment count imposed). The
same recorded reassignments as the batch screen's event log,
newest first, read now; printing it reassigns nothing.""",
            detail_header="Reassignment (as recorded)",
            actor_header="Reassigned by",
        )

    def reassigned_assignments_csv(self, batch_id: int) -> str | None:
        """One row per recorded reassignment, same rows as the sheet."""
        register = self._reassigned_register(batch_id)
        if register is None:
            return None
        _batch, reassigned = register
        return detail_actor_csv(
            reassigned,
            "reassigned_by",
            extra_column=(
                "median_reassigned_assignments_per_actor",
                median_reassigned_assignments_per_actor_text(reassigned),
            ),
        )
