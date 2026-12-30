"""Printable instructions history register sheet and CSV (batch).

Both read the same batch row and the same instructions-attached /
instructions-detached events the batch screen's event log carries
(the whole log, newest first), so the paper register cannot
disagree with the screen; the batch instructions sheet prints only
the version attached now, and every earlier attach, citation
correction, or detach otherwise sits inside the whole event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    BatchEventsStore,
    archived_banner,
    batch_event_register,
    event_register_csv,
)

_KINDS = ("instructions-attached", "instructions-detached")


def median_instruction_history_events_per_actor(
    events: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded instruction-history event count per actor
    named in this batch's register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). An event
    with no recorded actor stays outside the median rather than
    being invented as a named actor, and an actor with no
    recorded instruction-history event is not invented as a
    zero; with no named actor at all the median is undefined,
    never 0. No typical event count is invented."""
    return median_per_name((event["actor"] for event in events), strip_names=False)


def median_instruction_history_events_per_actor_text(
    events: Sequence[EventRow],
) -> str:
    return median_count_text(median_instruction_history_events_per_actor(events))


class InstructionsHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _history_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, _KINDS)

    def instructions_history_print_page(self, batch_id: int) -> bytes | None:
        """The batch's instruction attach/detach history as a clean
        printed sheet: every event newest first with its detail as
        recorded; no form. Printing it changes no citation."""
        register = self._history_register(batch_id)
        if register is None:
            return None
        batch, events = register
        attached = sum(1 for e in events if e["kind"] == "instructions-attached")
        detached = len(events) - attached
        median_text = median_instruction_history_events_per_actor_text(events)
        rows = (
            "".join(
                f"<tr><td>{esc(e['kind'])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in events
            )
            or '<tr><td colspan="4">No instruction version has been '
            "attached to or detached from this batch.</td></tr>"
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its instructions history prints as recorded",
        )
        body = (
            print_head(
                f"Printable instructions history — {esc(batch['name'])}", "56rem"
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/instructions-history.csv">Download
instructions history as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable instructions history — {esc(batch["name"])}</h1>
{archived}<p>Instruction events {len(events)}: attached {attached} ·
detached {detached}.
Median instruction-history events per actor: {median_text}.
Detaching is the undo before assignment;
after assignment the citation is corrected only by attaching the
right version with a written reason. The same recorded events as
the batch screen's event log, newest first, read now; printing
them changes no citation.</p>
<table><tr><th>Event</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def instructions_history_csv(self, batch_id: int) -> str | None:
        """One row per recorded attach/detach, same rows as the sheet."""
        register = self._history_register(batch_id)
        if register is None:
            return None
        _batch, events = register
        return event_register_csv(
            events,
            ["event", "detail", "by", "when"],
            extra_column=(
                "median_instruction_history_events_per_actor",
                median_instruction_history_events_per_actor_text(events),
            ),
        )
