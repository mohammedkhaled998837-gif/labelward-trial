"""Printable task exclusions register sheet and CSV (batch screen).

Both read the same batch row and the same task_excluded /
task_unexcluded events the batch screen's event log carries (the
whole log, newest first), so the paper register cannot disagree
with the screen; excluding a task is decided on the task screen
with who and why, and the batch-level record otherwise sits inside
the whole event log.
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

_KINDS = ("task_excluded", "task_unexcluded")


def median_exclusion_events_per_actor(
    events: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded exclusion event count per actor named in
    this batch's register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An event with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    exclusion event is not invented as a zero; with no named
    actor at all the median is undefined, never 0. No typical
    exclusion event count is invented."""
    return median_per_name((event["actor"] for event in events), strip_names=False)


def median_exclusion_events_per_actor_text(events: Sequence[EventRow]) -> str:
    return median_count_text(median_exclusion_events_per_actor(events))


class ExclusionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _exclusions_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, _KINDS)

    def exclusions_print_page(self, batch_id: int) -> bytes | None:
        """The batch's task exclusions and un-exclusions as a clean
        printed sheet: every recorded decision newest first with
        its detail as recorded; no form. Printing it excludes
        nothing."""
        register = self._exclusions_register(batch_id)
        if register is None:
            return None
        batch, events = register
        excluded = sum(1 for e in events if e["kind"] == "task_excluded")
        unexcluded = len(events) - excluded
        latest: dict[int, str] = {}
        for event in events:  # newest first: first sighting wins
            if event["item_id"] is not None:
                latest.setdefault(event["item_id"], event["kind"])
        currently = sum(1 for kind in latest.values() if kind == "task_excluded")
        rows = (
            "".join(
                f"<tr><td>{esc(e['kind'])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in events
            )
            or '<tr><td colspan="4">No task has been excluded '
            "from this batch.</td></tr>"
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its task exclusions print as recorded",
        )
        body = (
            print_head(f"Printable task exclusions — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/exclusions.csv">Download task
exclusions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable task exclusions — {esc(batch["name"])}</h1>
{archived}<p>Exclusion events {len(events)} = excluded {excluded}
+ unexcluded {unexcluded}. Currently excluded {currently}.
Median exclusion events per actor: {median_exclusion_events_per_actor_text(events)}
(the middle recorded exclusion event count per actor named in
this register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical exclusion event count imposed).
The same recorded decisions as the batch screen's event log, newest
first, read now; printing it excludes nothing.</p>
<table><tr><th>Action</th><th>Decision (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def exclusions_csv(self, batch_id: int) -> str | None:
        """One row per recorded decision, same rows as the sheet."""
        register = self._exclusions_register(batch_id)
        if register is None:
            return None
        _batch, events = register
        return event_register_csv(
            events,
            ["action", "detail", "actor", "when"],
            extra_column=(
                "median_exclusion_events_per_actor",
                median_exclusion_events_per_actor_text(events),
            ),
        )
