"""Printable label set register sheet and CSV (batch screen).

Both read the same batch label_set and the same label-change
events the batch screen's Label set section and Recent events
show, so the paper register cannot disagree with the screen; the
batch summary sheet carries finals per label, not the set itself
or who changed it.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_banner

_CHANGE_KINDS = ("label_added", "label_renamed", "label_removed")


def median_label_set_changes_per_actor(
    changes: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded label set change count per actor named
    in this batch's register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A change with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    change is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical change
    count is invented."""
    counts = sorted(
        Counter(
            c["actor"] for c in changes if c["actor"] and c["actor"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_label_set_changes_per_actor_text(
    changes: Sequence[EventRow],
) -> str:
    median = median_label_set_changes_per_actor(changes)
    return "undefined" if median is None else f"{float(median):.2f}"


class LabelSetPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_events(self, batch_id: int, limit: int) -> list[EventRow]: ...

    def count_events(self, batch_id: int) -> int: ...


class LabelSetPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelSetPrintStore: ...

    def _label_changes(self, batch_id: int) -> list[EventRow]:
        total = self.store.count_events(batch_id)
        events = self.store.list_events(batch_id, total) if total else []
        return [event for event in events if event["kind"] in _CHANGE_KINDS]

    def label_set_print_page(self, batch_id: int) -> bytes | None:
        """The label set as a clean printed sheet: current labels
        in set order, every recorded change newest first, no
        form. Printing it changes no label."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        changes = self._label_changes(batch_id)
        counts = {kind: 0 for kind in _CHANGE_KINDS}
        for change in changes:
            counts[change["kind"]] += 1
        current_rows = (
            "".join(
                f'<tr><td>{index}</td><td dir="auto">{esc(label)}</td></tr>'
                for index, label in enumerate(batch["label_set"], start=1)
            )
            or '<tr><td colspan="2">No labels in the set.</td></tr>'
        )
        change_rows = (
            "".join(
                f"<tr><td>{esc(change['kind'])}</td>"
                f'<td dir="auto">{esc(change["detail"] or "")}</td>'
                f'<td dir="auto">{esc(change["actor"] or "not recorded")}</td>'
                f"<td>{esc(change['created_at'])}</td></tr>"
                for change in changes
            )
            or '<tr><td colspan="4">No label set changes yet.</td></tr>'
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its label set prints as recorded",
        )
        body = (
            print_head(f"Printable label set — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/label-set.csv">Download label set as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable label set — {esc(batch["name"])}</h1>
{archived}<p>Current labels {len(batch["label_set"])}.
Changes {len(changes)}: added {counts["label_added"]} ·
renamed {counts["label_renamed"]} · removed {counts["label_removed"]}.
Median label set changes per actor: {median_label_set_changes_per_actor_text(changes)}
(the middle recorded label set change count per actor named in
this register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical change count imposed).
The same set and recorded changes as the batch screen, read now;
printing it adds, renames, and removes nothing, and a rename keeps
the old name in the change detail as recorded.</p>
<h2>Current labels</h2>
<table><tr><th>#</th><th>Label</th></tr>{current_rows}</table>
<h2>Changes, newest first</h2>
<table><tr><th>Change</th><th>Detail</th><th>By</th>
<th>When</th></tr>{change_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def label_set_csv(self, batch_id: int) -> str | None:
        """Current labels in set order, then changes newest
        first, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        changes = self._label_changes(batch_id)
        median_text = median_label_set_changes_per_actor_text(changes)
        writer.writerow(
            [
                "row",
                "label_or_detail",
                "by",
                "when",
                "median_label_set_changes_per_actor",
            ]
        )
        for label in batch["label_set"]:
            writer.writerow(["current", _csv_cell(label), "", "", median_text])
        for change in changes:
            writer.writerow(
                [
                    change["kind"],
                    _csv_cell(change["detail"] or ""),
                    _csv_cell(change["actor"] or ""),
                    change["created_at"],
                    median_text,
                ]
            )
        return out.getvalue()
