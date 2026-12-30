"""Printable rework note edits register sheet and CSV (batch screen).

Both read the same batch row and the same rework_note_edited
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; an edited send-back note otherwise sits inside the whole
event log, and the assignment screen shows only the note
standing now.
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


def median_rework_note_edits_per_actor(
    edits: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded rework note edit count per actor named in
    this batch's register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). An
    edit with no recorded actor stays outside the median
    rather than being invented as a named actor, and an actor
    with no recorded edit is not invented as a zero; with no
    named actor at all the median is undefined, never 0. No
    typical rework note edit count is invented."""
    counts = sorted(
        Counter(
            event["actor"]
            for event in edits
            if event["actor"] and event["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_rework_note_edits_per_actor_text(
    edits: Sequence[EventRow],
) -> str:
    median = median_rework_note_edits_per_actor(edits)
    return "undefined" if median is None else f"{float(median):.2f}"


class ReworkNoteEditsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _edits_register(self, batch_id: int) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("rework_note_edited",))

    def rework_note_edits_print_page(self, batch_id: int) -> bytes | None:
        """The batch's edited send-back notes as a clean printed
        sheet: every edit newest first with its detail as
        recorded; no form. Printing it edits nothing."""
        register = self._edits_register(batch_id)
        if register is None:
            return None
        batch, edits = register
        return batch_event_print_page(
            batch_id,
            batch,
            edits,
            title="Printable rework note edits",
            back_path="",
            back_label="Back to batch",
            csv_slug="rework-note-edits",
            csv_label="Download rework\nnote edits as CSV",
            empty_text="No rework note has been edited in this batch.",
            archived_tail="its rework note edits print as recorded",
            intro_lead="Rework note edits",
            intro=f"""Each edit names the
note before and after as recorded; the note standing now is on
the assignment screen.
Median rework note edits per actor: {median_rework_note_edits_per_actor_text(edits)}
(the middle recorded rework note edit count per actor named in
this register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical rework note edit count imposed).
The same recorded edits as the batch screen's event log, newest
first, read now; printing it edits nothing.""",
            detail_header="Edit (as recorded)",
            actor_header="Edited by",
        )

    def rework_note_edits_csv(self, batch_id: int) -> str | None:
        """One row per recorded edit, same rows as the sheet."""
        register = self._edits_register(batch_id)
        if register is None:
            return None
        _batch, edits = register
        return detail_actor_csv(
            edits,
            "edited_by",
            extra_column=(
                "median_rework_note_edits_per_actor",
                median_rework_note_edits_per_actor_text(edits),
            ),
        )
