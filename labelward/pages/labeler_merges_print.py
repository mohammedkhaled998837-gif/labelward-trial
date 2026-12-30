"""Printable labeler merge register (Labelers screen).

Both read the same store.list_labeler_merges rows as the
Labelers screen, newest first, so the paper register cannot
disagree with the screen; the printable roster carries current
labelers only, not this merge register.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_labelers import LabelerMergeRow
from ..store_batches_labelers import LabelerRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_standing_labeler_merges_per_kept_labeler(
    merges: Sequence[LabelerMergeRow],
) -> Fraction | None:
    """Median standing merge count per kept labeler named by a
    standing merge in the register: each such kept labeler
    weighted equally; the middle count, or the mean of the two
    middle counts for an even kept-labeler count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). An undone merge stays outside the
    median, a kept labeler with no standing merge is not
    invented as a zero, and with no standing merge at all the
    median is undefined, never 0. No typical merge count is
    invented."""
    counts = sorted(
        Counter(merge["keep_id"] for merge in merges if not merge["undone_at"]).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_standing_labeler_merges_per_kept_labeler_text(
    merges: Sequence[LabelerMergeRow],
) -> str:
    median = median_standing_labeler_merges_per_kept_labeler(merges)
    return "undefined" if median is None else f"{float(median):.2f}"


class LabelerMergesPrintStore(Protocol):
    def list_labeler_merges(self) -> list[LabelerMergeRow]: ...

    def list_labelers(self) -> list[LabelerRow]: ...


class LabelerMergesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> LabelerMergesPrintStore: ...

    def _merge_rows(
        self,
    ) -> list[tuple[LabelerMergeRow, str, str, str]]:
        names = {row["id"]: row["name"] for row in self.store.list_labelers()}
        return [
            (
                merge,
                names.get(merge["merged_id"], f"labeler {merge['merged_id']}"),
                names.get(merge["keep_id"], f"labeler {merge['keep_id']}"),
                "undone" if merge["undone_at"] else "standing",
            )
            for merge in self.store.list_labeler_merges()
        ]

    def labeler_merges_print_page(self) -> bytes:
        """The merge register as a clean printed sheet: every
        merge newest first, undone named, no form. Names are the
        records' current names, as the Labelers screen lists
        them now."""
        rows = self._merge_rows()
        undone = sum(1 for _, _, _, standing in rows if standing == "undone")
        median_text = median_standing_labeler_merges_per_kept_labeler_text(
            [merge for merge, _, _, _ in rows]
        )
        body_rows = (
            "".join(
                f"<tr><td>#{merge['id']}</td>"
                f'<td dir="auto">{esc(merged_name)} '
                f"(labeler {merge['merged_id']})</td>"
                f'<td dir="auto">{esc(keep_name)} '
                f"(labeler {merge['keep_id']})</td>"
                f"<td>{esc(standing)}"
                + (f" {esc(merge['undone_at'])}" if merge["undone_at"] else "")
                + "</td>"
                f'<td dir="auto">{esc(merge["merged_by"] or "not recorded")}</td>'
                f"<td>{esc(merge['created_at'])}</td></tr>"
                for merge, merged_name, keep_name, standing in rows
            )
            or '<tr><td colspan="6">No labeler merges yet.</td></tr>'
        )
        body = (
            print_head("Printable labeler merges", "56rem")
            + f"""<p class="no-print"><a href="/labelers">Back to labelers</a>
<a href="/labelers/merges.csv">Download labeler merges as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeler merges</h1>
<p>Merges {len(rows)}. Standing {len(rows) - undone}. Undone {undone}.
Median standing labeler merges per kept labeler: {median_text}
(the middle standing merge count per kept labeler named by a
standing merge in this register, each such kept labeler weighted
equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical merge count
imposed). The same register as the Labelers screen, newest first,
read now; printing it merges and undoes nothing, and an undone
merge stays named as undone. Names are the records' current
names.</p>
<table><tr><th>Merge</th><th>Merged in</th><th>Kept</th>
<th>Standing</th><th>Merged by</th><th>When</th></tr>{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def labeler_merges_csv(self) -> str:
        """One row per merge, same rows as the sheet."""
        rows = self._merge_rows()
        median_text = median_standing_labeler_merges_per_kept_labeler_text(
            [merge for merge, _, _, _ in rows]
        )
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "merge",
                "merged_id",
                "merged_name_current",
                "keep_id",
                "keep_name_current",
                "standing",
                "merged_by",
                "created_at",
                "undone_at",
                "median_standing_labeler_merges_per_kept_labeler",
            ]
        )
        for merge, merged_name, keep_name, standing in rows:
            writer.writerow(
                [
                    merge["id"],
                    merge["merged_id"],
                    _csv_cell(merged_name),
                    merge["keep_id"],
                    _csv_cell(keep_name),
                    standing,
                    _csv_cell(merge["merged_by"] or ""),
                    _csv_cell(merge["created_at"]),
                    _csv_cell(merge["undone_at"] or ""),
                    median_text,
                ]
            )
        return out.getvalue()
