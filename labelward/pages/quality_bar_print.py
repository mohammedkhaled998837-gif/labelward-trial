"""Printable quality-bar register for one batch.

Both read the same batch row and the same quality_bar_set /
quality_bar_cleared events the batch screen's "Quality bar for
automatic send-back" section is built from, so the paper register
cannot disagree with the screen; the batch summary sheet carries
the current bar as one identity line, not who set or cleared it
over time. The bar is the lead's own percent, set by name; the
program invents no bar of its own.
"""

import csv
import io
from collections import Counter
from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from ..store_common import DETECTION_FINAL_MATCH_NOTE, _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head

_BAR_KINDS = ("quality_bar_set", "quality_bar_cleared")


def median_quality_bar_decisions_per_actor(
    changes: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded quality-bar decision count per named actor
    in this batch: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside rather than being invented as a named
    actor, and an actor with no recorded decision is not invented
    as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is invented,
    and no quality bar is invented: the bar stays the lead's own
    percent."""
    counts = sorted(
        Counter(
            actor.strip()
            for row in changes
            if isinstance((actor := row.get("actor")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_quality_bar_decisions_per_actor_text(
    changes: Iterable[Mapping[str, object]],
) -> str:
    median = median_quality_bar_decisions_per_actor(changes)
    return "undefined" if median is None else f"{float(median):.2f}"


class QualityBarPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_events(self, batch_id: int, limit: int) -> list[EventRow]: ...

    def count_events(self, batch_id: int) -> int: ...


class QualityBarPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> QualityBarPrintStore: ...

    def _bar_register(
        self, batch_id: int
    ) -> tuple[BatchRow, str, str, list[EventRow]] | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        if batch["task_type"] == "detection":
            current = (
                "No quality bar applies to this batch: a bar is a "
                "percent match with the final label, and "
                + DETECTION_FINAL_MATCH_NOTE
                + "."
            )
            set_by = ""
        elif batch["quality_bar_percent"] is not None:
            current = f"{batch['quality_bar_percent']:.2f}% match with the final label"
            set_by = batch["quality_bar_set_by"] or ""
        else:
            current = "none set — no automatic send-back"
            set_by = ""
        total = self.store.count_events(batch_id)
        changes = [
            event
            for event in self.store.list_events(batch_id, total)
            if event["kind"] in _BAR_KINDS
        ]
        return batch, current, set_by, changes

    def quality_bar_print_page(self, batch_id: int) -> bytes | None:
        """The quality-bar register as a clean printed sheet: the
        current bar as the screen names it and every set/cleared
        change newest first, no form. Printing sets and clears
        nothing."""
        register = self._bar_register(batch_id)
        if register is None:
            return None
        batch, current, set_by, changes = register
        set_count = sum(1 for e in changes if e["kind"] == "quality_bar_set")
        cleared_count = len(changes) - set_count
        current_line = (
            f"Current bar: {esc(current)}"
            + (f", set by {esc(set_by)}" if set_by else "")
            + "."
        )
        body_rows = (
            "".join(
                f"<tr><td>{esc(event['kind'])}</td>"
                f'<td dir="auto">{esc(event["detail"] or "")}</td>'
                f'<td dir="auto">{esc(event["actor"] or "not recorded")}</td>'
                f"<td>{esc(event['created_at'])}</td></tr>"
                for event in changes
            )
            or '<tr><td colspan="4">No quality-bar change recorded yet.</td></tr>'
        )
        body = (
            print_head(f"Printable quality bar — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/quality-bar.csv">Download quality bar
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable quality bar — {esc(batch["name"])}</h1>
<p>{current_line} Changes {len(changes)}. Set {set_count}.
Cleared {cleared_count}.
Median quality-bar decisions per actor: \
{median_quality_bar_decisions_per_actor_text(changes)} (the middle
recorded set/cleared decision count per named actor in this batch,
each such actor weighted equally; NIST/SEMATECH e-Handbook
1.3.5.1, no typical decision count imposed). The same register as
the batch screen,
read now; the bar is the lead's own percent set by name, and no
bar set is named as such, never read as a bar of zero. Printing
it sets and clears nothing.</p>
<table><tr><th>Change</th><th>Detail</th><th>By</th><th>When</th></tr>
{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def quality_bar_csv(self, batch_id: int) -> str | None:
        """Current row plus one row per change, same register as
        the sheet."""
        register = self._bar_register(batch_id)
        if register is None:
            return None
        _batch, current, set_by, changes = register
        out = io.StringIO()
        writer = csv.writer(out)
        median_text = median_quality_bar_decisions_per_actor_text(changes)
        writer.writerow(
            [
                "row_type",
                "detail",
                "actor",
                "created_at",
                "median_quality_bar_decisions_per_actor",
            ]
        )
        writer.writerow(
            ["current", _csv_cell(current), _csv_cell(set_by), "", median_text]
        )
        for event in changes:
            writer.writerow(
                [
                    event["kind"],
                    _csv_cell(event["detail"] or ""),
                    _csv_cell(event["actor"] or ""),
                    _csv_cell(event["created_at"]),
                    median_text,
                ]
            )
        return out.getvalue()
