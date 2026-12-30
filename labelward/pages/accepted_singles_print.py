"""Printable accepted singles register sheet and CSV (batch screen).

Both read the same quality single_labeled_tasks rows the
delivery note counts, so the paper register cannot disagree with
the screen; the batch screen's Single-labeled tasks section only
carries the accept-all form, and who accepted which single, why,
and when otherwise shows only on each task page.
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
from .register_common import archived_banner


class AcceptedSinglesPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def quality(self, batch_id: int) -> QualityReportRow: ...


def median_accepted_singles_per_acceptor(
    tasks: Sequence[SingleLabeledTaskRow],
) -> Fraction | None:
    """Median currently accepted single count per acceptor named
    in this batch's register: each such acceptor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even acceptor count (NIST/SEMATECH e-Handbook
    of Statistical Methods, 1.3.5.1 Measures of Location). An
    accepted single with no recorded acceptor stays outside
    the median rather than being invented as a named acceptor,
    and an acceptor with no accepted single in this batch is
    not invented as a zero; with no named acceptor at all the
    median is undefined, never 0. No typical accepted-single
    count is invented."""
    counts = sorted(
        Counter(
            task["accepted_by"]
            for task in tasks
            if task["accepted_by"] and task["accepted_by"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_accepted_singles_per_acceptor_text(
    tasks: Sequence[SingleLabeledTaskRow],
) -> str:
    median = median_accepted_singles_per_acceptor(tasks)
    return "undefined" if median is None else f"{float(median):.2f}"


def _final_text(task: SingleLabeledTaskRow) -> str:
    if task["final_label"]:
        return task["final_label"]
    labels = [a["label"] for a in task["final_annotations"]]
    return ", ".join(labels) if labels else "not recorded"


class AcceptedSinglesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> AcceptedSinglesPrintStore: ...

    def _accepted_singles(self, batch_id: int) -> list[SingleLabeledTaskRow]:
        return self.store.quality(batch_id)["single_labeled_tasks"]

    def accepted_singles_print_page(self, batch_id: int) -> bytes | None:
        """The accepted singles as a clean printed sheet: every
        task whose final is an accepted single label, in task
        order, with labeler, acceptor, reason, and when; no
        form. Printing it accepts and undoes nothing."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        tasks = self._accepted_singles(batch_id)
        acceptors = sorted({t["accepted_by"] or "not recorded" for t in tasks})
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(t["external_id"])}</td>'
                f'<td dir="auto">{esc(_final_text(t))}</td>'
                f'<td dir="auto">{esc(t["labeler_name"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(t["accepted_by"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(t["reason"] or "not recorded")}</td>'
                f"<td>{esc(t['accepted_at'] or 'not recorded')}</td></tr>"
                for t in tasks
            )
            or '<tr><td colspan="6">No single label has been '
            "accepted as final in this batch.</td></tr>"
        )
        archived = archived_banner(
            batch["archived_at"],
            batch["archived_by"],
            "its accepted singles print as recorded",
        )
        body = (
            print_head(f"Printable accepted singles — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/accepted-singles.csv">Download accepted
singles as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable accepted singles — {esc(batch["name"])}</h1>
{archived}<p>Accepted singles {len(tasks)}.
Acceptors {len(acceptors)}.
Median accepted singles per acceptor: {median_accepted_singles_per_acceptor_text(tasks)}
(the middle currently accepted single count per acceptor named in
this register, each such acceptor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical accepted-single count imposed).
The same accepted single-labeled
finals as the
batch screen and delivery note, read now; printing it accepts and
undoes nothing, and a single nobody accepted is not listed.</p>
<table><tr><th>Task</th><th>Final</th><th>Labeled by</th>
<th>Accepted by</th><th>Why</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def accepted_singles_csv(self, batch_id: int) -> str | None:
        """One row per accepted single, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "task",
                "final",
                "labeled_by",
                "accepted_by",
                "why",
                "when",
                "median_accepted_singles_per_acceptor",
            ]
        )
        tasks = self._accepted_singles(batch_id)
        median_text = median_accepted_singles_per_acceptor_text(tasks)
        for task in tasks:
            writer.writerow(
                [
                    _csv_cell(task["external_id"]),
                    _csv_cell(_final_text(task)),
                    _csv_cell(task["labeler_name"] or ""),
                    _csv_cell(task["accepted_by"] or ""),
                    _csv_cell(task["reason"] or ""),
                    task["accepted_at"] or "",
                    median_text,
                ]
            )
        return out.getvalue()
