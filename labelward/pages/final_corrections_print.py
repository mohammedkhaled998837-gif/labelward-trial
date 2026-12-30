"""Printable final-corrections sheet and CSV for one batch.

Both read the same store.list_final_corrections rows as the batch
screen's Final corrections section, so the paper cannot disagree
with the screen. A withdrawn correction stays named with who
withdrew it and why, and is never read as standing; the counts by
status sit beside the total.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..items_sheet import _boxes_text
from ..store_admin_types import FinalCorrectionRow
from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import CORRECTION_CSV_FIELDS, correction_csv_cells


class FinalCorrectionsPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_final_corrections(self, batch_id: int) -> list[FinalCorrectionRow]: ...


def median_final_corrections_per_actor(
    corrections: Iterable[Mapping[str, object]],
) -> Fraction | None:
    """Median recorded final-correction count per named actor in
    this batch: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even
    actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A correction with
    no recorded actor stays outside rather than being invented
    as a named actor, and an actor with no recorded correction
    is not invented as a zero; with no named actor at all the
    median is undefined, never 0. No typical correction count
    is invented."""
    counts = sorted(
        Counter(
            actor.strip()
            for row in corrections
            if isinstance((actor := row.get("corrected_by")), str) and actor.strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_final_corrections_per_actor_text(
    corrections: Iterable[Mapping[str, object]],
) -> str:
    median = median_final_corrections_per_actor(corrections)
    return "undefined" if median is None else f"{float(median):.2f}"


def _previous_text(row: FinalCorrectionRow) -> str:
    return row["previous_label"] or _boxes_text(row["previous_annotations"])


def _new_text(row: FinalCorrectionRow) -> str:
    return row["new_label"] or _boxes_text(row["new_annotations"])


class FinalCorrectionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> FinalCorrectionsPrintStore: ...

    def final_corrections_print_page(self, batch_id: int) -> bytes | None:
        """Every correction to a delivered final on one clean sheet:
        task, old final to new final, delivery version move, status,
        new fact and reason, no form."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        corrections = self.store.list_final_corrections(batch_id)
        statuses: dict[str, int] = {}
        for row in corrections:
            statuses[row["status"]] = statuses.get(row["status"], 0) + 1
        status_text = (
            " · ".join(
                f"{esc(status)} {count}" for status, count in sorted(statuses.items())
            )
            or "no corrections yet"
        )
        rows = (
            "".join(
                f"<tr><td>{esc(row['external_id'])}</td>"
                f"<td>{esc(_previous_text(row))} "
                f"({esc(row['previous_provenance'] or '')})</td>"
                f"<td>{esc(_new_text(row))} (adjudicated)</td>"
                f"<td>{row['previous_version_no']} -&gt; {row['version_no']}</td>"
                f"<td>{esc(row['status'])}</td>"
                f"<td>{esc(row['corrected_by'])}</td>"
                f'<td dir="auto">{esc(row["new_fact"])}</td>'
                f'<td dir="auto">{esc(row["reason"])}</td>'
                f"<td>{esc(row['created_at'])}</td>"
                f"<td>{esc(row['withdrawn_by'] or '')}</td>"
                f'<td dir="auto">{esc(row["withdraw_reason"] or "")}</td></tr>'
                for row in corrections
            )
            or '<tr><td colspan="11">No delivered final has been corrected.</td></tr>'
        )
        body = (
            print_head(f"Printable final corrections — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/final-corrections.csv">Download final
corrections as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable final corrections — {esc(batch["name"])}</h1>
<p>Corrections {len(corrections)} · {status_text}.
Median final corrections per actor: \
{median_final_corrections_per_actor_text(corrections)} (the middle
recorded correction count per named actor in this batch, each such
actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical correction count imposed). The same
corrections as the batch screen's Final corrections section; a
withdrawn correction is named with who withdrew it and why, and the
prior delivery version is current again.</p>
<table><tr><th>Task</th><th>Previous final</th><th>New final</th>
<th>Delivery version</th><th>Status</th><th>Corrected by</th>
<th>New fact</th><th>Reason</th><th>At</th><th>Withdrawn by</th>
<th>Withdraw reason</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def final_corrections_csv(self, batch_id: int) -> str | None:
        """One row per correction, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        corrections = self.store.list_final_corrections(batch_id)
        median_text = median_final_corrections_per_actor_text(corrections)
        return csv_text(
            [
                "batch",
                "correction_id",
                *CORRECTION_CSV_FIELDS,
                "created_at",
                "recorded_date",
                "withdrawn_by",
                "withdrawn_at",
                "withdraw_reason",
                "median_final_corrections_per_actor",
            ],
            (
                [
                    _csv_cell(batch["name"]),
                    row["id"],
                    *correction_csv_cells(
                        row,
                        _previous_text(row),
                        _new_text(row),
                        _csv_cell(row["status"]),
                    ),
                    row["created_at"],
                    row["recorded_date"] or "",
                    _csv_cell(row["withdrawn_by"] or ""),
                    row["withdrawn_at"] or "",
                    _csv_cell(row["withdraw_reason"] or ""),
                    median_text,
                ]
                for row in corrections
            ),
        )
