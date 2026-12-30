"""Printable all-batch review-sample decisions register and CSV.

Both read the same review_sample_drawn / review_sample_cancelled /
review_sample_restored events the batch screens recorded, across
batches, newest first, so the paper register cannot disagree with
the record. The per-batch sample-draws and sample-cancellations
sheets cover one batch each, so who drew, cancelled, or restored
each sample otherwise has no one paper trace across the whole
operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_review_sample import SampleDecisionRow4024
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_csv

_DECISION_LABELS4024 = {
    "review_sample_drawn": "drawn",
    "review_sample_cancelled": "cancelled",
    "review_sample_restored": "restored",
}


def median_sample_decisions_per_batch(
    entries: Sequence[SampleDecisionRow4024],
) -> Fraction | None:
    """Median recorded review-sample decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded review-sample decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_sample_decisions_per_batch_text(
    entries: Sequence[SampleDecisionRow4024],
) -> str:
    return median_count_text(median_sample_decisions_per_batch(entries))


def median_all_sample_decisions_per_actor(
    entries: Sequence[SampleDecisionRow4024],
) -> Fraction | None:
    """Median recorded review-sample decision count per named
    actor across batches in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median, with no actor invented for it; an actor with
    no recorded decision is not invented as a zero; with no
    named actor at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_sample_decisions_per_actor_text(
    entries: Sequence[SampleDecisionRow4024],
) -> str:
    return median_count_text(median_all_sample_decisions_per_actor(entries))


class AllSampleDecisionsPrintStore4024(Protocol):
    def list_sample_decision_events4024(
        self,
    ) -> list[SampleDecisionRow4024]: ...


class AllSampleDecisionsPrintPagesMixin4024:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllSampleDecisionsPrintStore4024: ...

    def _all_sample_decisions_register4024(
        self,
    ) -> list[SampleDecisionRow4024]:
        return self.store.list_sample_decision_events4024()

    def all_sample_decisions_print_page4024(self) -> bytes:
        """Every recorded sample decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it changes no sample."""
        entries = self._all_sample_decisions_register4024()
        median_text = median_sample_decisions_per_batch_text(entries)
        actor_median_text = median_all_sample_decisions_per_actor_text(entries)
        drawn = sum(1 for e in entries if e["kind"] == "review_sample_drawn")
        cancelled = sum(1 for e in entries if e["kind"] == "review_sample_cancelled")
        restored = sum(1 for e in entries if e["kind"] == "review_sample_restored")
        summary = (
            f"Decisions {len(entries)} = Drawn {drawn} "
            f"+ Cancelled {cancelled} + Restored {restored}"
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
                f"<td>{esc(_DECISION_LABELS4024[e['kind']])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="5">No review-sample decision has '
            "been recorded.</td></tr>"
        )
        body = (
            print_head("Printable review-sample decisions", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/sample-decisions.csv">Download review-sample
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable review-sample decisions</h1>
<p>{summary}. Median review-sample decisions per batch: {median_text}
(the middle recorded draw/cancellation/restoration
decision count per batch named in this register, each such
batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical decision count imposed).
Median review-sample decisions per actor across batches: {actor_median_text}
(the middle recorded draw/cancellation/restoration decision
count per named actor across batches, each such actor weighted
equally; a decision with no recorded actor stays outside).
Each entry names the batch as
recorded now, the decision, the recorded detail, and who
decided, newest first, read now; printing it changes no
sample.</p>
<table><tr><th>Batch</th><th>Decision</th>
<th>Detail (as recorded)</th><th>Decided by</th><th>When</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_sample_decisions_csv4024(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_sample_decisions_register4024()
        return decision_csv(
            entries,
            kind_header="decision",
            kind_labels=_DECISION_LABELS4024,
            extra_column=(
                "median_sample_decisions_per_batch",
                median_sample_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_sample_decisions_per_actor",
                    median_all_sample_decisions_per_actor_text(entries),
                ),
            ),
        )
