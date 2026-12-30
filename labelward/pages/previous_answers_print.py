"""Printable previous-answers register sheet and CSV (batch page).

Both read the same submission_history rows submit() archives when
an answer is replaced (newest first), so the paper register cannot
disagree with the screen; the batch screen shows current answers
only, so a replaced answer otherwise sits inside each task.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_work_submit import PreviousAnswerRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def _previous_answer_text(row: PreviousAnswerRow) -> str:
    if row["label"]:
        return row["label"]
    labels = [str(a.get("label") or "") for a in row["annotations"]]
    labels = [label for label in labels if label]
    if labels:
        return f"{len(labels)} annotation(s): {', '.join(labels)}"
    return "not recorded"


def median_previous_answers_per_labeler(
    answers: Sequence[PreviousAnswerRow],
) -> Fraction | None:
    """Median recorded previous-answer count per labeler named
    in the register: each such labeler weighted equally; the
    middle count, or the mean of the two middle counts for an
    even labeler count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A previous answer
    with no recorded labeler name stays outside the median
    rather than being invented as a named labeler, and a
    labeler with no recorded previous answer is not invented
    as a zero; with no named labeler at all the median is
    undefined, never 0. No typical previous-answer count is
    imposed."""
    counts = sorted(
        Counter(
            answer["labeler_name"]
            for answer in answers
            if answer["labeler_name"] and answer["labeler_name"].strip()
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_previous_answers_per_labeler_text(
    answers: Sequence[PreviousAnswerRow],
) -> str:
    median = median_previous_answers_per_labeler(answers)
    return "undefined" if median is None else f"{float(median):.2f}"


class PreviousAnswersPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_previous_answers(self, batch_id: int) -> list[PreviousAnswerRow]: ...


class PreviousAnswersPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> PreviousAnswersPrintStore: ...

    def _previous_answers_register3900(
        self, batch_id: int
    ) -> tuple[BatchRow, list[PreviousAnswerRow]] | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        return batch, self.store.list_previous_answers(batch_id)

    def previous_answers_print_page(self, batch_id: int) -> bytes | None:
        """The batch's replaced previous answers as a clean printed
        sheet, newest first, note as recorded; no form. Printing
        it records nothing."""
        register = self._previous_answers_register3900(batch_id)
        if register is None:
            return None
        batch, answers = register
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(r["external_id"])}</td>'
                f'<td dir="auto">{esc(r["labeler_name"])}</td>'
                f'<td dir="auto">{esc(_previous_answer_text(r))}</td>'
                f'<td dir="auto">{esc(r["note"] or "not recorded")}</td>'
                f"<td>{esc(r['submitted_at'])}</td>"
                f"<td>{esc(r['archived_at'])}</td></tr>"
                for r in answers
            )
            or '<tr><td colspan="6">No previous answer has been '
            "replaced in this batch.</td></tr>"
        )
        standing = (
            f"<p><strong>Archived</strong> at "
            f"{esc(batch['archived_at'] or '')} by "
            f"{esc(batch['archived_by'] or '')}: this batch is "
            f"read-only, and its previous answers print as "
            f"recorded.</p>"
            if batch["archived_at"]
            else "<p><strong>Not archived.</strong> Its recorded "
            "previous answers print as recorded.</p>"
        )
        body = (
            print_head(f"Printable previous answers — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
<a href="/batch/{batch_id}/previous-answers.csv">Download previous
answers as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable previous answers — {esc(batch["name"])}</h1>
{standing}<p>Previous answers {len(answers)}.
Median previous answers per labeler: {median_previous_answers_per_labeler_text(answers)}
(the middle recorded previous-answer count per labeler named in
this register, each such labeler weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical previous-answer
count imposed). An answer replaced
by a later submission stays on record here; the batch screen shows
current answers only. The same archived answers submit() recorded,
newest first, read now; printing it records nothing.</p>
<table><tr><th>Task</th><th>Labeler</th><th>Previous answer</th>
<th>Note (as recorded)</th><th>Submitted</th><th>Replaced</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def previous_answers_csv(self, batch_id: int) -> str | None:
        """One row per replaced previous answer, same rows as sheet."""
        register = self._previous_answers_register3900(batch_id)
        if register is None:
            return None
        _batch, answers = register
        out = io.StringIO()
        writer = csv.writer(out)
        median_text = median_previous_answers_per_labeler_text(answers)
        writer.writerow(
            [
                "task",
                "labeler",
                "previous_answer",
                "note",
                "submitted",
                "replaced",
                "median_previous_answers_per_labeler",
            ]
        )
        for row in answers:
            writer.writerow(
                [
                    _csv_cell(row["external_id"]),
                    _csv_cell(row["labeler_name"]),
                    _csv_cell(_previous_answer_text(row)),
                    _csv_cell(row["note"] or "not recorded"),
                    row["submitted_at"],
                    row["archived_at"],
                    median_text,
                ]
            )
        return out.getvalue()
