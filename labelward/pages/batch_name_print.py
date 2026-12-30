"""Printable batch name register sheet and CSV (batch screen).

Both read the same batch row and the same batch_renamed events
the batch screen's event log carries (the whole log, newest
first), so the paper register cannot disagree with the screen;
the Correct this batch section only renames or deletes, and the
recorded renames otherwise sit inside the whole event log.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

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


def median_renames_per_renamer(
    renames: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded rename count per renamer named in the
    register: each such renamer weighted equally; the middle
    count, or the mean of the two middle counts for an even
    renamer count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A rename with no
    recorded renamer stays outside the median rather than being
    invented as a named renamer, and a renamer with no recorded
    rename is not invented as a zero; with no named renamer at
    all the median is undefined, never 0. No typical rename
    count is imposed."""
    counts = sorted(
        Counter(
            actor.strip()
            for event in renames
            if (actor := event["actor"]) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_renames_per_renamer_text(renames: Sequence[EventRow]) -> str:
    median = median_renames_per_renamer(renames)
    return "undefined" if median is None else f"{float(median):.2f}"


class BatchNamePrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchEventsStore: ...

    def _name_register(self, batch_id: int) -> tuple[BatchRow, list[EventRow]] | None:
        return batch_event_register(self.store, batch_id, ("batch_renamed",))

    def batch_name_print_page(self, batch_id: int) -> bytes | None:
        """The batch's recorded renames as a clean printed sheet:
        current name, then every rename newest first with who and
        when; no form. Printing it renames nothing."""
        register = self._name_register(batch_id)
        if register is None:
            return None
        batch, renames = register
        renamers = sorted({e["actor"] or "not recorded" for e in renames})
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in renames
            )
            or '<tr><td colspan="3">This batch has never been renamed.</td></tr>'
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its name history prints as recorded",
        )
        body = (
            print_head(f"Printable batch name history — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/name-history.csv">Download batch name
history as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch name history — {esc(batch["name"])}</h1>
{archived}<p>Current name: {esc(batch["name"])}.
Renames {len(renames)}. Renamers {len(renamers)}.
Median renames per renamer: {median_renames_per_renamer_text(renames)}. The same
recorded renames as the batch screen's event log, newest first,
read now; printing it renames nothing.</p>
<table><tr><th>Change (old -&gt; new, as recorded)</th>
<th>Renamed by</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def batch_name_csv(self, batch_id: int) -> str | None:
        """Current name row, then one row per recorded rename,
        same rows as the sheet."""
        register = self._name_register(batch_id)
        if register is None:
            return None
        batch, renames = register
        out = io.StringIO()
        writer = csv.writer(out)
        median = median_renames_per_renamer_text(renames)
        writer.writerow(
            ["state", "detail", "renamed_by", "when", "median_renames_per_renamer"]
        )
        writer.writerow(["current", _csv_cell(batch["name"]), "", "", median])
        for event in renames:
            writer.writerow(
                [
                    "rename",
                    _csv_cell(event["detail"] or ""),
                    _csv_cell(event["actor"] or ""),
                    event["created_at"],
                    median,
                ]
            )
        return out.getvalue()
