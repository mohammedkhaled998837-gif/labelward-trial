"""Printable labeler name-swaps register (Labelers screen).

Both read the same recorded labeler_names_swapped events,
newest first, so the paper register cannot disagree with the
record; the printable merges register covers merges only, not
name swaps.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_labelers import LabelerNameSwapRow
from ..store_common import _csv_cell
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class NameSwapsPrintStore(Protocol):
    def list_labeler_name_swaps(self) -> list[LabelerNameSwapRow]: ...


def median_name_swaps_per_actor(
    swaps: Sequence[LabelerNameSwapRow],
) -> Fraction | None:
    """Median recorded name swap count per recorded actor named
    in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A swap with no actor
    recorded stays in the register but is not grouped under an
    invented actor; with no recorded actor at all the median is
    undefined, never 0. No typical swap count is invented."""
    counts = sorted(Counter(swap["actor"] for swap in swaps if swap["actor"]).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_text5063(swaps: Sequence[LabelerNameSwapRow]) -> str:
    median = median_name_swaps_per_actor(swaps)
    return "undefined" if median is None else f"{float(median):.2f}"


class NameSwapsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> NameSwapsPrintStore: ...

    def labeler_name_swaps_print_page(self) -> bytes:
        """The name-swaps register as a clean printed sheet:
        every recorded swap newest first, no form. Printing it
        swaps nothing back."""
        swaps = self.store.list_labeler_name_swaps()
        actors = {swap["actor"] for swap in swaps if swap["actor"]}
        body_rows = (
            "".join(
                f"<tr><td>#{swap['id']}</td>"
                f'<td dir="auto">{esc(swap["detail"] or "")}</td>'
                f'<td dir="auto">{esc(swap["actor"] or "not recorded")}</td>'
                f"<td>{esc(swap['created_at'])}</td></tr>"
                for swap in swaps
            )
            or '<tr><td colspan="4">No labeler names have been swapped yet.</td></tr>'
        )
        body = (
            print_head("Printable labeler name swaps", "56rem")
            + f"""<p class="no-print"><a href="/labelers">Back to labelers</a>
<a href="/labelers/name-swaps.csv">Download labeler name swaps as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeler name swaps</h1>
<p>Name swaps {len(swaps)}. Recorded actors {len(actors)}.
Median name swaps per recorded actor: {_median_text5063(swaps)}
(the middle recorded swap count per recorded actor named in
this register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical swap count imposed; a swap with
no actor recorded is not grouped under an invented actor).
The same recorded swaps the Labelers screen corrects, newest
first, read now; printing it swaps nothing back, and answers
stay attached to their original labeler records.</p>
<table><tr><th>Swap</th><th>Names swapped</th>
<th>Corrected by</th><th>When</th></tr>{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def labeler_name_swaps_csv(self) -> str:
        """One row per recorded swap, same rows as the sheet."""
        out = io.StringIO()
        writer = csv.writer(out)
        swaps = self.store.list_labeler_name_swaps()
        writer.writerow(
            ["swap", "actor", "detail", "created_at", "median_name_swaps_per_actor"]
        )
        for swap in swaps:
            writer.writerow(
                [
                    swap["id"],
                    _csv_cell(swap["actor"] or ""),
                    _csv_cell(swap["detail"] or ""),
                    _csv_cell(swap["created_at"]),
                    _median_text5063(swaps),
                ]
            )
        return out.getvalue()
