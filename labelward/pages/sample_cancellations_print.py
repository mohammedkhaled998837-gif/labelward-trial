"""Printable sample cancellations/restorations register and CSV.

Both read the same batch row and the same review_sample_cancelled /
review_sample_restored events the batch screen's event log carries
(the whole log, newest first), so the paper register cannot
disagree with the screen. Restoring a sample clears the
cancellation fields on the sample row, so a past cancellation and
its restoration otherwise sit inside the whole event log, and the
sample sheets show only the standing status.
"""

import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    BatchEventsStore,
    archived_banner,
    batch_event_register,
)

_SAMPLE_CANCELLATION_KINDS = ("review_sample_cancelled", "review_sample_restored")


def _sample_cancellation_action(event: EventRow) -> str:
    return "cancelled" if event["kind"] == "review_sample_cancelled" else "restored"


def median_sample_cancellation_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded sample cancellation/restoration decision
    count per actor named in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median rather than being invented as a named actor, and
    an actor with no recorded decision is not invented as a
    zero; with no named actor at all the median is undefined,
    never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_sample_cancellation_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_sample_cancellation_decisions_per_actor(entries))


class SampleCancellationsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _sample_cancellations_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, _SAMPLE_CANCELLATION_KINDS)

    def sample_cancellations_print_page(self, batch_id: int) -> bytes | None:
        """The batch's sample cancellations and restorations as a
        clean printed sheet: every entry newest first with its
        detail as recorded; no form. Printing it changes nothing."""
        register = self._sample_cancellations_register(batch_id)
        if register is None:
            return None
        batch, entries = register
        cancelled = sum(1 for e in entries if e["kind"] == "review_sample_cancelled")
        restored = len(entries) - cancelled
        median_text = median_sample_cancellation_decisions_per_actor_text(entries)
        rows = (
            "".join(
                f"<tr><td>{_sample_cancellation_action(e)}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="4">No review sample has been cancelled '
            "or restored in this batch.</td></tr>"
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its sample cancellations and restorations print as recorded",
        )
        body = (
            print_head(
                "Printable sample cancellations and restorations — "
                f"{esc(batch['name'])}",
                "56rem",
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/review-sample">Back to
review samples</a>
<a href="/batch/{batch_id}/sample-cancellations.csv">Download sample
cancellations and restorations as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable sample cancellations and restorations — {esc(batch["name"])}</h1>
{archived}<p>Sample cancellations and restorations {len(entries)}.
Cancelled {cancelled}. Restored {restored}.
Median sample cancellation and restoration decisions per actor: {median_text}
(the middle recorded cancellation/restoration decision count per
actor named in this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Each cancellation
names its reason as recorded; restoring a sample clears that
reason from the sample itself, so this register keeps the trace.
The same recorded entries as the batch screen's event log, newest
first, read now; printing it changes nothing.</p>
<table><tr><th>Action</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def sample_cancellations_csv(self, batch_id: int) -> str | None:
        """One row per recorded entry, same rows as the sheet."""
        register = self._sample_cancellations_register(batch_id)
        if register is None:
            return None
        _batch, entries = register
        median_text = median_sample_cancellation_decisions_per_actor_text(entries)
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "action",
                "detail",
                "by",
                "when",
                "median_sample_cancellation_decisions_per_actor",
            ]
        )
        for event in entries:
            writer.writerow(
                [
                    _sample_cancellation_action(event),
                    _csv_cell(event["detail"] or ""),
                    _csv_cell(event["actor"] or "not recorded"),
                    event["created_at"],
                    median_text,
                ]
            )
        return out.getvalue()
