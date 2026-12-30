"""Printable accepted singles register across batches and CSV.

Both read the same quality single_labeled_tasks rows each batch
screen and delivery note counts, newest batch first and task
order inside a batch, so the paper register cannot disagree with
the screens. The per-batch accepted singles sheet covers one
batch each, so the currently accepted singles otherwise have no
one paper trace across the whole operation.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_quality_types import QualityReportRow, SingleLabeledTaskRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_accepted_singles_per_batch(
    entries: Sequence[tuple[str, SingleLabeledTaskRow]],
) -> Fraction | None:
    """Median currently accepted single count per batch named in
    the register: each such batch weighted equally (batch names
    are unique, so counting by the printed name counts batches);
    the middle count, or the mean of the two middle counts for
    an even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch with no
    accepted single is not in the register and is not invented
    as a zero; with none at all the median is undefined, never
    0. No typical accepted-single count is invented."""
    counts = sorted(Counter(name for name, _ in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_accepted_singles_per_batch_text(
    entries: Sequence[tuple[str, SingleLabeledTaskRow]],
) -> str:
    median = median_accepted_singles_per_batch(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_accepted_singles_per_acceptor(
    entries: Sequence[tuple[str, SingleLabeledTaskRow]],
) -> Fraction | None:
    """Median currently accepted single count per named acceptor
    across batches: each such acceptor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even acceptor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). An accepted single
    with no recorded acceptor stays outside the median rather
    than being invented as a named acceptor, and an acceptor
    with no accepted single in the register is not invented as
    a zero; with no named acceptor at all the median is
    undefined, never 0. No typical accepted-single count is
    invented."""
    counts = sorted(
        Counter(
            task["accepted_by"].strip()
            for _, task in entries
            if task["accepted_by"] and task["accepted_by"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_accepted_singles_per_acceptor_text(
    entries: Sequence[tuple[str, SingleLabeledTaskRow]],
) -> str:
    median = median_all_accepted_singles_per_acceptor(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


class AllAcceptedSinglesPrintStore4063(Protocol):
    def list_batches(self) -> list[BatchRow]: ...

    def quality(self, batch_id: int) -> QualityReportRow: ...


def _final_text4063(task: SingleLabeledTaskRow) -> str:
    if task["final_label"]:
        return task["final_label"]
    labels = [a["label"] for a in task["final_annotations"]]
    return ", ".join(labels) if labels else "not recorded"


class AllAcceptedSinglesPrintPagesMixin4063:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllAcceptedSinglesPrintStore4063: ...

    def _all_accepted_singles_register4063(
        self,
    ) -> list[tuple[str, SingleLabeledTaskRow]]:
        entries: list[tuple[str, SingleLabeledTaskRow]] = []
        for batch in self.store.list_batches():
            for task in self.store.quality(batch["id"])["single_labeled_tasks"]:
                entries.append((batch["name"], task))
        return entries

    def all_accepted_singles_print_page4063(self) -> bytes:
        """Every currently accepted single as a clean printed
        sheet: newest batch first, task order inside a batch;
        no form. Printing it accepts and undoes nothing."""
        entries = self._all_accepted_singles_register4063()
        batches = sorted({name for name, _ in entries})
        acceptors = sorted({t["accepted_by"] or "not recorded" for _, t in entries})
        counts_line = (
            f"Accepted singles {len(entries)}. Batches {len(batches)}. "
            f"Acceptors {len(acceptors)}. "
            "Median accepted singles per batch: "
            f"{median_accepted_singles_per_batch_text(entries)} "
            "(the middle currently accepted single count per batch "
            "named in this register, each such batch weighted "
            "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical "
            "accepted-single count imposed). "
            "Median accepted singles per acceptor across batches: "
            f"{median_all_accepted_singles_per_acceptor_text(entries)} "
            "(the middle currently accepted single count per named "
            "acceptor across batches, each such acceptor weighted "
            "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical "
            "accepted-single count imposed)."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(name)}</td>'
                f'<td dir="auto">{esc(t["external_id"])}</td>'
                f'<td dir="auto">{esc(_final_text4063(t))}</td>'
                f'<td dir="auto">{esc(t["labeler_name"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(t["accepted_by"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(t["reason"] or "not recorded")}</td>'
                f"<td>{esc(t['accepted_at'] or 'not recorded')}</td></tr>"
                for name, t in entries
            )
            or '<tr><td colspan="7">No single label has been '
            "accepted as final in any batch.</td></tr>"
        )
        body = (
            print_head("Printable accepted singles across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/all-accepted-singles.csv">Download accepted singles
across batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable accepted singles across batches</h1>
<p>{counts_line} Each entry
names the batch as recorded now, the task, its final, who labeled
it, who accepted it, the written reason, and when, newest batch
first, read now; printing it accepts and undoes nothing, and a
single nobody accepted is not listed.</p>
<table><tr><th>Batch</th><th>Task</th><th>Final</th>
<th>Labeled by</th><th>Accepted by</th><th>Why</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_accepted_singles_csv4063(self) -> str:
        """One row per accepted single, same rows as the sheet."""
        entries = self._all_accepted_singles_register4063()
        out = io.StringIO()
        writer = csv.writer(out)
        median_text = median_accepted_singles_per_batch_text(entries)
        acceptor_median_text = median_all_accepted_singles_per_acceptor_text(entries)
        writer.writerow(
            [
                "batch",
                "task",
                "final",
                "labeled_by",
                "accepted_by",
                "why",
                "when",
                "median_accepted_singles_per_batch",
                "median_all_accepted_singles_per_acceptor",
            ]
        )
        for name, task in entries:
            writer.writerow(
                [
                    _csv_cell(name),
                    _csv_cell(task["external_id"]),
                    _csv_cell(_final_text4063(task)),
                    _csv_cell(task["labeler_name"] or ""),
                    _csv_cell(task["accepted_by"] or ""),
                    _csv_cell(task["reason"] or ""),
                    task["accepted_at"] or "",
                    median_text,
                    acceptor_median_text,
                ]
            )
        return out.getvalue()
