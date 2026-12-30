"""Printable batch event log sheet and CSV (batch screen events).

Both read the same store.list_events rows as the batch screen's
Recent events, newest first, so the paper log cannot disagree with
the screen; the sheet carries the whole log, not only the latest
30 the screen shows.
"""

import csv
import io
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import TYPE_CHECKING

from ..store_admin_types import EventRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import BatchEventsStore


def median_events_per_kind(
    events: Iterable[Mapping[str, object]],
) -> Decimal | None:
    """Median event count per recorded kind: the middle kind
    count, or the mean of the two middle counts for an even
    number of kinds (NIST/SEMATECH e-Handbook 1.3.5.1). Kinds
    with no event are not invented rows, and an empty log is
    undefined, never 0; no typical count is set."""
    kinds: dict[str, int] = {}
    for event in events:
        kind = str(event["kind"])
        kinds[kind] = kinds.get(kind, 0) + 1
    if not kinds:
        return None
    counts = sorted(kinds.values())
    middle = len(counts) // 2
    if len(counts) % 2:
        return Decimal(counts[middle])
    return (Decimal(counts[middle - 1]) + Decimal(counts[middle])) / 2


def median_events_per_kind_text(
    events: Iterable[Mapping[str, object]],
) -> str:
    median = median_events_per_kind(events)
    return "undefined" if median is None else format(median, ".2f")


class EventsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _all_events(self, batch_id: int) -> list[EventRow]:
        total = self.store.count_events(batch_id)
        return self.store.list_events(batch_id, total) if total else []

    def events_print_page(self, batch_id: int) -> bytes | None:
        """The whole batch event log as a clean printed sheet:
        newest first, kind counts beside the total, no form."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        events = self._all_events(batch_id)
        kinds: dict[str, int] = {}
        for event in events:
            kinds[event["kind"]] = kinds.get(event["kind"], 0) + 1
        kind_text = (
            " · ".join(f"{esc(kind)} {count}" for kind, count in sorted(kinds.items()))
            or "no kinds yet"
        )
        median_text = median_events_per_kind_text(events)
        rows = (
            "".join(
                f"<tr><td>{event['id']}</td><td>{esc(event['created_at'])}</td>"
                f"<td>{esc(event['kind'])}</td>"
                f"<td>{esc(event['actor'] or '')}</td>"
                f'<td dir="auto">{esc(event["detail"] or "")}</td>'
                "<td>"
                f"{event['item_id'] if event['item_id'] is not None else ''}"
                "</td></tr>"
                for event in events
            )
            or '<tr><td colspan="6">No events yet.</td></tr>'
        )
        body = (
            print_head(f"Printable event log — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/events.csv">Download event log as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable event log — {esc(batch["name"])}</h1>
<p>Events {len(events)} · {kind_text}. Median events per kind {median_text}
(the middle kind count over
the kinds recorded, or the mean of the two middle counts; kinds
with no event are not invented rows, and with no events it is
undefined, never 0; median definition: NIST/SEMATECH e-Handbook
1.3.5.1). No typical events-per-kind count is set. The same
events as the batch screen's Recent events, newest first, whole
log on paper.</p>
<table><tr><th>#</th><th>At</th><th>Kind</th><th>Actor</th>
<th>Detail</th><th>Task id</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def events_csv(self, batch_id: int) -> str | None:
        """One row per event, newest first, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "event_id",
                "kind",
                "actor",
                "detail",
                "item_id",
                "at",
                "median_events_per_kind",
            ]
        )
        events = self._all_events(batch_id)
        median_cell = median_events_per_kind_text(events)
        if median_cell == "undefined":
            median_cell = ""
        for event in events:
            writer.writerow(
                [
                    _csv_cell(batch["name"]),
                    event["id"],
                    _csv_cell(event["kind"]),
                    _csv_cell(event["actor"] or ""),
                    _csv_cell(event["detail"] or ""),
                    event["item_id"] if event["item_id"] is not None else "",
                    event["created_at"],
                    median_cell,
                ]
            )
        return out.getvalue()
