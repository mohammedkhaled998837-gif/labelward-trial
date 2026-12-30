"""Printable span review decisions register and CSV.

Both read the same span review history rows the corrections,
withdrawals, and restores recorded, newest first, so the paper
register cannot disagree with the record. The batch span review
sheet shows current entries only, so who corrected, withdrew, or
restored an entry and why otherwise leaves no paper trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_span_review import SpanReviewDecisionRow
from .register_common import correction_decision_action, queue_decision_print_page
from .register_csv import correction_decision_csv


def median_span_review_decisions_per_batch(
    entries: Sequence[SpanReviewDecisionRow],
) -> Fraction | None:
    """Median recorded span review decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded span review decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented."""
    counts = sorted(Counter(e["batch_name"] for e in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_span_review_decisions_per_batch_text(
    entries: Sequence[SpanReviewDecisionRow],
) -> str:
    median = median_span_review_decisions_per_batch(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_span_review_decisions_per_actor(
    entries: Sequence[SpanReviewDecisionRow],
) -> Fraction | None:
    """Median recorded span review decision count per named actor
    across batches: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even
    actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A decision with no
    recorded actor stays outside the median, with no actor
    invented for it; an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median
    is undefined, never 0. No typical decision count is
    invented."""
    counts = sorted(
        Counter(
            actor
            for entry in entries
            if entry["actor"] and (actor := entry["actor"].strip())
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_span_review_decisions_per_actor_text(
    entries: Sequence[SpanReviewDecisionRow],
) -> str:
    median = median_all_span_review_decisions_per_actor(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


class SpanReviewDecisionsPrintStore(Protocol):
    def list_span_review_decision_events(
        self,
    ) -> list[SpanReviewDecisionRow]: ...


class SpanReviewDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> SpanReviewDecisionsPrintStore: ...

    def _span_review_decisions_register3977(
        self,
    ) -> list[SpanReviewDecisionRow]:
        return self.store.list_span_review_decision_events()

    def span_review_decisions_print_page(self) -> bytes:
        """Every recorded span review decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it changes nothing."""
        entries = self._span_review_decisions_register3977()
        median_text = median_span_review_decisions_per_batch_text(entries)
        actor_median_text = median_all_span_review_decisions_per_actor_text(entries)
        return queue_decision_print_page(
            entries,
            title="Printable span review decisions",
            csv_slug="span-review/decisions",
            csv_label="Download span review\ndecisions as CSV",
            empty_text="No span review decision has been recorded.",
            intro=f"""Median span review decisions per batch: {median_text}
(the middle recorded span review decision count per batch named
in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Median span review decisions per actor across batches: {actor_median_text}
(the middle recorded span review decision count per named actor
across batches, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed; a decision with no recorded actor stays outside the
median with no actor invented for it, an actor with no recorded
decision is not invented as a zero, and with no named actor at
all the median is undefined, never zero). Each entry names the
batch and the task and reviewer as recorded now, with the old and
new values, the reason, and who decided, newest first, read now;
printing it changes nothing.""",
            subject_header="Task",
            person_header="Reviewer",
            subject_key="task",
            person_key="reviewer",
            action=correction_decision_action,
        )

    def span_review_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._span_review_decisions_register3977()
        return correction_decision_csv(
            entries,
            [("task", "task"), ("reviewer", "reviewer")],
            correction_decision_action,
            extra_column=(
                "median_span_review_decisions_per_batch",
                median_span_review_decisions_per_batch_text(entries),
            ),
            extra_columns=[
                (
                    "median_all_span_review_decisions_per_actor",
                    median_all_span_review_decisions_per_actor_text(entries),
                )
            ],
        )
