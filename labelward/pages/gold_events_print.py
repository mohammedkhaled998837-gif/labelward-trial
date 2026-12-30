"""Printable gold events register sheet and CSV (gold screen).

Both read the same batch row and the same gold_added /
gold_imported / gold_assigned / gold_withdrawn / gold_restored
events the batch screen's event log carries (the whole log,
newest first), so the paper register cannot disagree with the
screen; the gold tasks register prints the current gold rows,
while the decisions themselves otherwise sit inside the whole
event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    BatchEventsStore,
    archived_banner,
    batch_event_register,
)

_KINDS = (
    "gold_added",
    "gold_imported",
    "gold_assigned",
    "gold_withdrawn",
    "gold_restored",
)


def median_gold_events_per_actor(
    events: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded gold event count per actor named in this
    batch's register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An event with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    gold event is not invented as a zero; with no named actor
    at all the median is undefined, never 0. No typical gold
    event count is invented."""
    return median_per_name((event["actor"] for event in events), strip_names=False)


def median_gold_events_per_actor_text(events: Sequence[EventRow]) -> str:
    return median_count_text(median_gold_events_per_actor(events))


class GoldEventsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _gold_events_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, _KINDS)

    def gold_events_print_page(self, batch_id: int) -> bytes | None:
        """The batch's gold decisions as a clean printed sheet:
        every recorded decision newest first with its detail as
        recorded; no form. Printing it changes no gold task."""
        register = self._gold_events_register(batch_id)
        if register is None:
            return None
        batch, events = register
        counts = {kind: sum(1 for e in events if e["kind"] == kind) for kind in _KINDS}
        rows = (
            "".join(
                f"<tr><td>{esc(e['kind'])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in events
            )
            or '<tr><td colspan="4">No gold decisions have been '
            "recorded for this batch.</td></tr>"
        )
        summary = (
            f"Gold events {len(events)} = added {counts['gold_added']} "
            f"+ imported {counts['gold_imported']} "
            f"+ assigned {counts['gold_assigned']} "
            f"+ withdrawn {counts['gold_withdrawn']} "
            f"+ restored {counts['gold_restored']}."
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its gold decisions print as recorded",
        )
        body = (
            print_head(f"Printable gold events — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/gold">Back to gold</a>
<a href="/batch/{batch_id}/gold-events.csv">Download gold
events as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold events — {esc(batch["name"])}</h1>
{archived}<p>{summary}
Median gold events per actor: {median_gold_events_per_actor_text(events)}
(the middle recorded gold event count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical gold event count imposed).
The same recorded decisions
as the batch screen's event log, newest first, read now; printing
it changes no gold task.</p>
<table><tr><th>Action</th><th>Decision (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def gold_events_csv(self, batch_id: int) -> str | None:
        """One row per recorded decision, same rows as the sheet."""
        register = self._gold_events_register(batch_id)
        if register is None:
            return None
        _batch, events = register
        median_text = median_gold_events_per_actor_text(events)
        return csv_text(
            [
                "action",
                "detail",
                "actor",
                "when",
                "median_gold_events_per_actor",
            ],
            (
                [
                    event["kind"],
                    _csv_cell(event["detail"] or ""),
                    _csv_cell(event["actor"] or "not recorded"),
                    event["created_at"],
                    median_text,
                ]
                for event in events
            ),
        )
