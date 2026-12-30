"""Printable all-batch final corrections register and CSV.

Both read the same final_corrections rows the per-batch final
corrections sheet reads, across every batch newest first, so the
paper register cannot disagree with the record. The batch sheet
shows one batch only, so who corrected or withdrew a delivered
final in another batch and why otherwise leaves no single paper
trace.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..items_sheet import _boxes_text
from ..store_admin_types import AllFinalCorrectionRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_final_corrections_per_batch(
    entries: Sequence[AllFinalCorrectionRow],
) -> Fraction | None:
    """Median recorded final-correction count per batch named in
    the register: each such batch weighted equally (batch names
    are unique, so counting by the printed name counts batches);
    the middle count, or the mean of the two middle counts for an
    even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Current, superseded,
    and withdrawn rows all count as recorded corrections. A batch
    with no recorded final correction is not in the register and
    is not invented as a zero; with no correction at all the
    median is undefined, never 0. No typical correction count is
    invented."""
    counts = sorted(Counter(e["batch_name"] for e in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_final_corrections_per_batch_text(
    entries: Sequence[AllFinalCorrectionRow],
) -> str:
    median = median_final_corrections_per_batch(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_final_corrections_per_actor(
    entries: Sequence[AllFinalCorrectionRow],
) -> Fraction | None:
    """Median recorded final-correction count per named actor
    across batches in the register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). Current,
    superseded, and withdrawn rows all count as recorded
    corrections by their recorded corrector. A correction with
    no recorded actor stays outside the median, with no actor
    invented for it; an actor with no recorded correction is
    not invented as a zero; with no named actor at all the
    median is undefined, never 0. No typical correction count
    is invented."""
    counts = sorted(
        Counter(
            e["corrected_by"].strip()
            for e in entries
            if e["corrected_by"] and e["corrected_by"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_final_corrections_per_actor_text(
    entries: Sequence[AllFinalCorrectionRow],
) -> str:
    median = median_all_final_corrections_per_actor(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


class AllFinalCorrectionsPrintStore(Protocol):
    def list_all_final_corrections(self) -> list[AllFinalCorrectionRow]: ...


def _previous_text3989(row: AllFinalCorrectionRow) -> str:
    return row["previous_label"] or _boxes_text(row["previous_annotations"])


def _new_text3989(row: AllFinalCorrectionRow) -> str:
    return row["new_label"] or _boxes_text(row["new_annotations"])


class AllFinalCorrectionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllFinalCorrectionsPrintStore: ...

    def _all_final_corrections_register3989(
        self,
    ) -> list[AllFinalCorrectionRow]:
        return self.store.list_all_final_corrections()

    def all_final_corrections_print_page(self) -> bytes:
        """Every recorded final correction across batches as a
        clean printed sheet, newest first; no form. Printing it
        changes nothing."""
        entries = self._all_final_corrections_register3989()
        current = sum(1 for e in entries if e["status"] == "current")
        withdrawn = sum(1 for e in entries if e["status"] == "withdrawn")
        median_text = median_final_corrections_per_batch_text(entries)
        actor_median_text = median_all_final_corrections_per_actor_text(entries)
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
                f"<td>{esc(e['external_id'])}</td>"
                f"<td>{esc(_previous_text3989(e))} -&gt; "
                f"{esc(_new_text3989(e))}</td>"
                f"<td>{e['previous_version_no']} -&gt; {e['version_no']}</td>"
                f"<td>{esc(e['status'])}</td>"
                f"<td>{esc(e['corrected_by'])}</td>"
                f'<td dir="auto">{esc(e["new_fact"])}</td>'
                f'<td dir="auto">{esc(e["reason"])}</td>'
                f"<td>{esc(e['created_at'])}</td>"
                f"<td>{esc(e['withdrawn_by'] or '')}</td>"
                f'<td dir="auto">{esc(e["withdraw_reason"] or "")}</td></tr>'
                for e in entries
            )
            or '<tr><td colspan="11">No delivered final has been corrected.</td></tr>'
        )
        body = (
            print_head("Printable final corrections across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/final-corrections.csv">Download final corrections
across batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable final corrections across batches</h1>
<p>Corrections {len(entries)}. current {current}.
withdrawn {withdrawn}.
Median final corrections per batch: {median_text}
(the middle recorded final-correction count per batch named in
this register, each such batch weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical correction count imposed).
Median final corrections per actor across batches: {actor_median_text}
(the middle recorded final-correction count per named actor
across batches, each such actor weighted equally; a correction
with no recorded actor stays outside).
Each entry names the batch as recorded
now, the task, the old final to the new final, the delivery
version move, the status, who corrected it, the new fact and
reason, and who withdrew it and why, newest first, read now;
printing it changes nothing.</p>
<table><tr><th>Batch</th><th>Task</th><th>Old final -&gt; new final</th>
<th>Version</th><th>Status</th><th>Corrected by</th><th>New fact</th>
<th>Reason</th><th>When</th><th>Withdrawn by</th>
<th>Withdraw reason</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_final_corrections_csv(self) -> str:
        """One row per recorded correction, same rows as the sheet."""
        entries = self._all_final_corrections_register3989()
        median_text = median_final_corrections_per_batch_text(entries)
        actor_median_text = median_all_final_corrections_per_actor_text(entries)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "external_id",
                "previous_label",
                "new_label",
                "previous_version_no",
                "version_no",
                "status",
                "corrected_by",
                "new_fact",
                "reason",
                "created_at",
                "withdrawn_by",
                "withdraw_reason",
                "median_final_corrections_per_batch",
                "median_all_final_corrections_per_actor",
            ]
        )
        for entry in entries:
            writer.writerow(
                [
                    _csv_cell(entry["batch_name"]),
                    _csv_cell(entry["external_id"]),
                    _csv_cell(_previous_text3989(entry)),
                    _csv_cell(_new_text3989(entry)),
                    entry["previous_version_no"],
                    entry["version_no"],
                    _csv_cell(entry["status"]),
                    _csv_cell(entry["corrected_by"]),
                    _csv_cell(entry["new_fact"]),
                    _csv_cell(entry["reason"]),
                    entry["created_at"],
                    _csv_cell(entry["withdrawn_by"] or ""),
                    _csv_cell(entry["withdraw_reason"] or ""),
                    median_text,
                    actor_median_text,
                ]
            )
        return out.getvalue()
