"""Printable archive decisions register sheet and CSV (archive page).

Both read the same batch row and the same batch-archived /
batch-restored events the batch screen's event log carries (the
whole log, newest first), so the paper register cannot disagree
with the screen; the archive sheet shows current standing only,
and restoring clears who archived it and why from the batch row,
so past decisions otherwise sit inside the whole event log.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import (
    BatchEventsStore,
    batch_event_register,
    decision_event_csv,
)

_DECISIONS = {"batch-archived": "archived", "batch-restored": "restored"}


def median_archive_history_decisions_per_actor(
    decisions: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded archive/restore decision count per actor
    named in this batch's register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median
    rather than being invented as a named actor, and an actor
    with no recorded decision is not invented as a zero; with
    no named actor at all the median is undefined, never 0. No
    typical decision count is invented."""
    counts = sorted(
        Counter(
            event["actor"]
            for event in decisions
            if event["actor"] and event["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_archive_history_decisions_per_actor_text(
    decisions: Sequence[EventRow],
) -> str:
    median = median_archive_history_decisions_per_actor(decisions)
    return "undefined" if median is None else f"{float(median):.2f}"


class ArchiveHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _archive_history_register(
        self, batch_id: int
    ) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, _DECISIONS)

    def archive_history_print_page(self, batch_id: int) -> bytes | None:
        """The batch's recorded archive/restore decisions as a
        clean printed sheet: every decision newest first with its
        detail as recorded; no form. Printing it records nothing."""
        register = self._archive_history_register(batch_id)
        if register is None:
            return None
        batch, decisions = register
        median_text = median_archive_history_decisions_per_actor_text(decisions)
        archived = sum(1 for e in decisions if e["kind"] == "batch-archived")
        restored = len(decisions) - archived
        rows = (
            "".join(
                f"<tr><td>{_DECISIONS[e['kind']]}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in decisions
            )
            or '<tr><td colspan="4">No archive decision has been recorded '
            "in this batch.</td></tr>"
        )
        standing = (
            f"<p><strong>Archived</strong> at "
            f"{esc(batch['archived_at'] or '')} by "
            f"{esc(batch['archived_by'] or '')}: this batch is "
            f"read-only, and its archive decisions print as "
            f"recorded.</p>"
            if batch["archived_at"]
            else "<p><strong>Not archived.</strong> Its recorded "
            "archive decisions print as recorded.</p>"
        )
        body = (
            print_head(f"Printable archive decisions — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/archive">Back to batch
archive</a>
<a href="/batch/{batch_id}/archive-history.csv">Download archive
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable archive decisions — {esc(batch["name"])}</h1>
{standing}<p>Archive decisions {len(decisions)} = archived {archived}
+ restored {restored}. Median archive decisions per actor: {median_text}
(the middle recorded archive/restore decision count per actor
named in this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). A decision later superseded by restoring or
archiving again stays on record here; the archive sheet shows the
current standing only. The same recorded decisions as the batch
screen's event log, newest first, read now; printing it records
nothing.</p>
<table><tr><th>Decision</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def archive_history_csv(self, batch_id: int) -> str | None:
        """One row per recorded decision, same rows as the sheet."""
        register = self._archive_history_register(batch_id)
        if register is None:
            return None
        _batch, decisions = register
        return decision_event_csv(
            decisions,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISIONS[kind],
            extra_column=(
                "median_archive_history_decisions_per_actor",
                median_archive_history_decisions_per_actor_text(decisions),
            ),
        )
