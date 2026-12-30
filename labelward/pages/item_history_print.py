"""Printable task history sheet and CSV for one task.

Both read the same rows as the task screen: this task's events
from store.list_events (the whole batch log filtered to the
task, newest first, not only the screen's latest slice) and its
final corrections from store.list_final_corrections. A withdrawn
correction stays named with who withdrew it and why.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..items_sheet import _boxes_text
from ..store_admin_types import EventRow, FinalCorrectionRow
from ..store_batches_types import BatchRow, ItemRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class ItemHistoryPrintStore(Protocol):
    def get_item(self, item_id: int) -> ItemRow | None: ...

    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_events(self, batch_id: int, limit: int) -> list[EventRow]: ...

    def count_events(self, batch_id: int) -> int: ...

    def list_final_corrections(self, batch_id: int) -> list[FinalCorrectionRow]: ...


def median_task_events_per_actor(
    events: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded event count per actor named on this task:
    each such actor weighted equally; the middle count, or the
    mean of the two middle counts for an even actor count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). An event with no recorded actor stays
    outside the median rather than being invented as a named
    actor, and an actor with no recorded event on this task is
    not invented as a zero; with no named actor at all the
    median is undefined, never 0. No typical event count is
    imposed."""
    per_actor: Counter[str] = Counter()
    for event in events:
        actor = event["actor"]
        if actor and actor.strip():
            per_actor[actor.strip()] += 1
    counts = sorted(per_actor.values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_task_events_per_actor_text(events: Sequence[EventRow]) -> str:
    median = median_task_events_per_actor(events)
    return "undefined" if median is None else f"{float(median):.2f}"


def _previous(row: FinalCorrectionRow) -> str:
    return row["previous_label"] or _boxes_text(row["previous_annotations"])


def _new(row: FinalCorrectionRow) -> str:
    return row["new_label"] or _boxes_text(row["new_annotations"])


class ItemHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ItemHistoryPrintStore: ...

    def _item_history(
        self, item_id: int
    ) -> tuple[ItemRow, BatchRow, list[EventRow], list[FinalCorrectionRow]] | None:
        item = self.store.get_item(item_id)
        if not item:
            return None
        batch = self.store.get_batch(item["batch_id"])
        if not batch:
            return None
        total = self.store.count_events(batch["id"])
        events = [
            event
            for event in (self.store.list_events(batch["id"], total) if total else [])
            if event["item_id"] == item_id
        ]
        corrections = [
            row
            for row in self.store.list_final_corrections(batch["id"])
            if row["item_id"] == item_id
        ]
        return item, batch, events, corrections

    def item_history_print_page(self, item_id: int) -> bytes | None:
        """One task's events and final corrections on a clean sheet."""
        found = self._item_history(item_id)
        if not found:
            return None
        item, batch, events, corrections = found
        kinds: dict[str, int] = {}
        for event in events:
            kinds[event["kind"]] = kinds.get(event["kind"], 0) + 1
        kind_text = (
            " · ".join(f"{esc(kind)} {count}" for kind, count in sorted(kinds.items()))
            or "no kinds yet"
        )
        event_rows = (
            "".join(
                f"<tr><td>{event['id']}</td><td>{esc(event['created_at'])}</td>"
                f"<td>{esc(event['kind'])}</td>"
                f"<td>{esc(event['actor'] or '')}</td>"
                f'<td dir="auto">{esc(event["detail"] or "")}</td></tr>'
                for event in events
            )
            or '<tr><td colspan="5">No events yet.</td></tr>'
        )
        correction_rows = (
            "".join(
                "<tr>"
                f"<td>Version {row['previous_version_no']} -&gt; "
                f"{row['version_no']}</td>"
                f"<td>{esc(_previous(row))}</td>"
                f"<td>{esc(_new(row))}</td>"
                f"<td>{esc(row['status'])}</td>"
                f"<td>{esc(row['corrected_by'])}</td>"
                f'<td dir="auto">{esc(row["new_fact"])} — {esc(row["reason"])}'
                + (
                    f"; withdrawn by {esc(row['withdrawn_by'] or '')}: "
                    f"{esc(row['withdraw_reason'] or '')}"
                    if row["status"] == "withdrawn"
                    else ""
                )
                + "</td></tr>"
                for row in corrections
            )
            or '<tr><td colspan="6">No final corrections yet.</td></tr>'
        )
        body = (
            print_head(f"Printable task history {esc(item['external_id'])}", "56rem")
            + f"""<p class="no-print"><a href="/item/{item_id}">Back to task</a>
<a href="/item/{item_id}/history.csv">Task history (CSV)</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable task history {esc(item["external_id"])}</h1>
<p>Batch {esc(batch["name"])}. Events {len(events)} ({kind_text}).
Median task events per actor: {median_task_events_per_actor_text(events)}
(the middle recorded event count per actor named on this task,
each such actor weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical event count imposed).
Corrections {len(corrections)}. The same task history and
correction history as the task screen, newest event first; a
withdrawn correction is named and never read as standing.</p>
<h2>Events</h2>
<table><tr><th>#</th><th>When</th><th>Kind</th><th>Actor</th>
<th>Detail</th></tr>{event_rows}</table>
<h2>Final corrections</h2>
<table><tr><th>Delivery version</th><th>Previous final</th>
<th>New final</th><th>Status</th><th>Corrected by</th>
<th>New fact and reason</th></tr>{correction_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def item_history_csv(self, item_id: int) -> str | None:
        """One row per event and per final correction for the task."""
        found = self._item_history(item_id)
        if not found:
            return None
        item, batch, events, corrections = found
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "section",
                "batch",
                "task",
                "id",
                "when",
                "kind_or_status",
                "actor",
                "detail",
                "previous_final",
                "new_final",
                "previous_version",
                "version",
                "median_task_events_per_actor",
            ]
        )
        median_text = median_task_events_per_actor_text(events)
        for event in events:
            writer.writerow(
                [
                    "event",
                    _csv_cell(batch["name"]),
                    _csv_cell(item["external_id"]),
                    event["id"],
                    event["created_at"],
                    event["kind"],
                    _csv_cell(event["actor"] or ""),
                    _csv_cell(event["detail"] or ""),
                    "",
                    "",
                    "",
                    "",
                    median_text,
                ]
            )
        for row in corrections:
            detail = f"{row['new_fact']} — {row['reason']}"
            if row["status"] == "withdrawn":
                detail += (
                    f"; withdrawn by {row['withdrawn_by'] or ''}: "
                    f"{row['withdraw_reason'] or ''}"
                )
            writer.writerow(
                [
                    "correction",
                    _csv_cell(batch["name"]),
                    _csv_cell(item["external_id"]),
                    row["id"],
                    row["created_at"],
                    row["status"],
                    _csv_cell(row["corrected_by"]),
                    _csv_cell(detail),
                    _csv_cell(_previous(row)),
                    _csv_cell(_new(row)),
                    row["previous_version_no"],
                    row["version_no"],
                    median_text,
                ]
            )
        return out.getvalue()
