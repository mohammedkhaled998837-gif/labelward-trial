"""Printable event log across batches and CSV.

Both read the same events rows the per-batch event log sheet
reads, across batches and including events recorded with no
batch, newest first, so the paper log cannot disagree with the
record. The per-batch sheet covers one batch only, so the whole
operation's recorded story otherwise has no one paper trace.
"""

import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_admin_types import AllEventRow4064
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_events_per_actor(
    entries: Sequence[AllEventRow4064],
) -> Fraction | None:
    """Median recorded event count per actor named in the log:
    each such actor weighted equally; the middle count, or the
    mean of the two middle counts for an even actor count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). An event with no recorded actor stays
    outside the median rather than being invented as a named
    actor, and an actor with no recorded event is not invented
    as a zero; with no named actor at all the median is
    undefined, never 0. No typical event count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_events_per_actor_text(
    entries: Sequence[AllEventRow4064],
) -> str:
    return median_count_text(median_events_per_actor(entries))


def median_events_per_batch(
    entries: Sequence[AllEventRow4064],
) -> Fraction | None:
    """Median recorded event count per batch named in the log:
    each such batch weighted equally; the middle count, or the
    mean of the two middle counts for an even batch count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). An event recorded with no batch
    stays outside the median rather than being invented as a
    named batch, and a batch with no recorded event is not
    invented as a zero; with no named batch at all the median
    is undefined, never 0. No typical event count is imposed."""
    return median_of_counts(
        Counter(
            name
            for entry in entries
            if (name := entry["batch_name"]) is not None and name.strip()
        ).values()
    )


def median_events_per_batch_text(
    entries: Sequence[AllEventRow4064],
) -> str:
    return median_count_text(median_events_per_batch(entries))


class AllEventsPrintStore4064(Protocol):
    def list_all_event_rows4064(self) -> list[AllEventRow4064]: ...


class AllEventsPrintPagesMixin4064:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllEventsPrintStore4064: ...

    def _all_events_register4064(self) -> list[AllEventRow4064]:
        return self.store.list_all_event_rows4064()

    def all_events_print_page4064(self) -> bytes:
        """Every recorded event as a clean printed sheet: each
        entry newest first as recorded; no form. Printing it
        records nothing."""
        entries = self._all_events_register4064()
        kinds = Counter(e["kind"] for e in entries)
        kind_counts = ", ".join(
            f"{kind} {count}" for kind, count in sorted(kinds.items())
        )
        counts_line = f"Events {len(entries)}"
        if kind_counts:
            counts_line += f" ({kind_counts})"
        counts_line += (
            f" Median events per actor: "
            f"{median_events_per_actor_text(entries)} (the middle "
            "recorded event count per actor named in this log, "
            "each such actor weighted equally; NIST/SEMATECH "
            "e-Handbook 1.3.5.1, no typical event count imposed)."
            f" Median events per batch: "
            f"{median_events_per_batch_text(entries)} (the middle "
            "recorded event count per batch named in this log, "
            "each such batch weighted equally; NIST/SEMATECH "
            "e-Handbook 1.3.5.1, no typical event count imposed)."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["task_id"] or "not recorded")}</td>'
                f"<td>{esc(e['kind'])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="6">No event has been recorded.</td></tr>'
        )
        body = (
            print_head("Printable event log across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/all-events.csv">Download event log across batches
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable event log across batches</h1>
<p>{counts_line} Each entry
names the batch and task as recorded now (not recorded when the
event carries neither), the kind, the recorded detail, and who
recorded it, newest first, read now; printing it
records nothing.</p>
<table><tr><th>Batch</th><th>Task</th><th>Kind</th>
<th>Detail (as recorded)</th><th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_events_csv4064(self) -> str:
        """One row per recorded event, same rows as the sheet."""
        entries = self._all_events_register4064()
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "batch",
                "task",
                "kind",
                "detail",
                "by",
                "when",
                "median_events_per_actor",
                "median_events_per_batch",
            ]
        )
        median_text = median_events_per_actor_text(entries)
        batch_median_text = median_events_per_batch_text(entries)
        for entry in entries:
            writer.writerow(
                [
                    _csv_cell(entry["batch_name"] or "not recorded"),
                    _csv_cell(entry["task_id"] or "not recorded"),
                    entry["kind"],
                    _csv_cell(entry["detail"] or "not recorded"),
                    _csv_cell(entry["actor"] or "not recorded"),
                    entry["created_at"],
                    median_text,
                    batch_median_text,
                ]
            )
        return out.getvalue()
