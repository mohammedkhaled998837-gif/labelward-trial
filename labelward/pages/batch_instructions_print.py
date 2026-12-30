"""Printable batch instructions citation (batch screen section).

Reads the same store.batch_instructions row the batch screen's
"Labeling instructions" section reads, so the paper citation
cannot disagree with the screen; the batch summary sheet carries
only the set and version, and the all-sets instructions sheet
does not say what this batch cites.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_instructions_types import AssignmentVersionRow, BatchInstructionsRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_assignments_per_cited_version(
    cited: Sequence[AssignmentVersionRow],
) -> Fraction | None:
    """Median assignment count per instruction version cited by
    this batch's assignments: each cited version weighted
    equally; the middle count, or the mean of the two middle
    counts for an even cited-version count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A version no assignment cites is not in the
    cited list and is not invented as a zero; with no cited
    version at all the median is undefined, never 0. No typical
    assignment count is invented."""
    counts = sorted(row["assignments"] for row in cited)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_assignments_per_cited_version_text(
    cited: Sequence[AssignmentVersionRow],
) -> str:
    median = median_assignments_per_cited_version(cited)
    return "undefined" if median is None else f"{float(median):.2f}"


class BatchInstructionsPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def batch_instructions(self, batch: BatchRow) -> BatchInstructionsRow | None: ...


class BatchInstructionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BatchInstructionsPrintStore: ...

    def _citation_rows(
        self, batch: BatchRow
    ) -> list[tuple[str, str, str, str, str, str]]:
        attached = self.store.batch_instructions(batch)
        if attached is None:
            return [
                (
                    batch["name"],
                    "none recorded",
                    "",
                    "",
                    "",
                    "No instructions recorded for this batch.",
                )
            ]
        rows = [
            (
                batch["name"],
                "attached",
                attached["set_name"],
                str(attached["version_no"]),
                attached["status"],
                attached["text"],
            )
        ]
        for cited in attached["assignment_versions"]:
            rows.append(
                (
                    batch["name"],
                    "assignment citation",
                    cited["set_name"],
                    str(cited["version_no"]),
                    "",
                    cited["label"],
                )
            )
        return rows

    def batch_instructions_print_page(self, batch_id: int) -> bytes | None:
        """The batch's instruction citation as a clean printed
        sheet: attached version with its text and every version
        assignments cite, no form. Nothing attached is named as
        such, never read as cited; newer versions are never
        retro-applied. Printing records and attaches nothing."""
        batch = self.store.get_batch(batch_id)
        if batch is None:
            return None
        attached = self.store.batch_instructions(batch)
        rows = self._citation_rows(batch)
        cited_count = len(attached["assignment_versions"]) if attached else 0
        median_text = median_assignments_per_cited_version_text(
            attached["assignment_versions"] if attached else []
        )
        body_rows = "".join(
            f'<tr><td dir="auto">{esc(standing)}</td>'
            f'<td dir="auto">{esc(set_name)}'
            + (f" version {esc(version)}" if version else "")
            + f"</td><td>{esc(status)}</td>"
            f'<td dir="auto">{esc(detail)}</td></tr>'
            for _, standing, set_name, version, status, detail in rows
        )
        body = (
            print_head(f"Printable batch instructions: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/instructions.csv">Download batch
instructions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch instructions</h1>
<p>Batch <span dir="auto">{esc(batch["name"])}</span>.
Attached {1 if attached else 0}. Cited versions {cited_count}.
Median assignments per cited version: {median_text} — the middle
assignment count per cited version, each cited version weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a version no
assignment cites is not invented as a zero, and no typical
assignment count is set.
The same citation as the batch screen, read now; assignments keep
citing the version they were worked under and newer versions are
never retro-applied. Printing it records and attaches nothing.</p>
<table><tr><th>Standing</th><th>Instruction set</th><th>Status</th>
<th>Text / citation</th></tr>
{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def batch_instructions_csv(self, batch_id: int) -> str | None:
        """One row per citation standing, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if batch is None:
            return None
        attached = self.store.batch_instructions(batch)
        median_text = median_assignments_per_cited_version_text(
            attached["assignment_versions"] if attached else []
        )
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "standing",
                "set",
                "version",
                "status",
                "detail",
                "median_assignments_per_cited_version",
            ]
        )
        for row in self._citation_rows(batch):
            writer.writerow([_csv_cell(value) for value in row] + [median_text])
        return out.getvalue()
