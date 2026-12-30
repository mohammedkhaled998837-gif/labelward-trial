"""Printable send-backs register sheet and CSV (batch screen).

Both read the same batch row and the same rework_requested events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen;
the rework queue lists only standing open items, and a send-back
decision otherwise sits inside the whole event log.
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


def median_send_backs_per_actor(
    sent_back: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded send-back count per actor named in this
    batch's register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A send-back with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    send-back is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical send-back
    count is invented."""
    counts = sorted(
        Counter(
            event["actor"]
            for event in sent_back
            if event["actor"] and event["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_send_backs_per_actor_text(sent_back: Sequence[EventRow]) -> str:
    median = median_send_backs_per_actor(sent_back)
    return "undefined" if median is None else f"{float(median):.2f}"


class SendBacksPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _send_backs_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("rework_requested",))

    def send_backs_print_page(self, batch_id: int) -> bytes | None:
        """The batch's send-backs as a clean printed sheet: every
        send-back newest first with its detail as recorded; no
        form. Printing it sends nothing back."""
        register = self._send_backs_register(batch_id)
        if register is None:
            return None
        batch, sent_back = register
        return batch_event_print_page(
            batch_id,
            batch,
            sent_back,
            title="Printable send-backs",
            back_path="",
            back_label="Back to batch",
            csv_slug="send-backs",
            csv_label="Download send-backs\nas CSV",
            empty_text="Nothing has been sent back in this batch.",
            archived_tail="its send-backs print as recorded",
            intro_lead="Send-backs",
            intro=f"""Sending work back
returns the submitted answer for rework with the note recorded
here. Median send-backs per actor: {median_send_backs_per_actor_text(sent_back)}
(the middle recorded send-back count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical send-back count imposed). The
same recorded send-backs as the batch screen's event log,
newest first, read now; printing it sends nothing back.""",
            detail_header="Send-back (as recorded)",
            actor_header="Sent back by",
        )

    def send_backs_csv(self, batch_id: int) -> str | None:
        """One row per recorded send-back, same rows as the sheet."""
        register = self._send_backs_register(batch_id)
        if register is None:
            return None
        _batch, sent_back = register
        return detail_actor_csv(
            sent_back,
            "sent_back_by",
            extra_column=(
                "median_send_backs_per_actor",
                median_send_backs_per_actor_text(sent_back),
            ),
        )
