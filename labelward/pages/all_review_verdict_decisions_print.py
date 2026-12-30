"""Printable all-batch review verdict decisions register and CSV.

Both read the same review_verdict / review_verdict_cleared events
the batch screens recorded, across batches, newest first, so the
paper register cannot disagree with the record. The per-batch
review verdicts and cleared verdicts sheets cover one batch each,
so who recorded or cleared each verdict otherwise has no one
paper trace across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_review_sample import ReviewVerdictDecisionRow4013
from .register_common import kind_decision_print_page
from .register_csv import all_batch_decision_csv

_ACTIONS4013 = {
    "review_verdict": "recorded",
    "review_verdict_cleared": "cleared",
}


def median_review_verdict_decisions_per_batch(
    entries: Sequence[ReviewVerdictDecisionRow4013],
) -> Fraction | None:
    """Median recorded review verdict decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded decision is not in the
    register and is not invented as a zero; with no decision at
    all the median is undefined, never 0. No typical decision
    count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_review_verdict_decisions_per_batch_text(
    entries: Sequence[ReviewVerdictDecisionRow4013],
) -> str:
    return median_count_text(median_review_verdict_decisions_per_batch(entries))


def median_all_review_verdict_decisions_per_actor(
    entries: Sequence[ReviewVerdictDecisionRow4013],
) -> Fraction | None:
    """Median recorded review verdict decision count per named
    actor across batches in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median, with no actor invented for it; an actor with no
    recorded decision is not invented as a zero; with no named
    actor at all the median is undefined, never 0. No typical
    decision count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_review_verdict_decisions_per_actor_text(
    entries: Sequence[ReviewVerdictDecisionRow4013],
) -> str:
    return median_count_text(median_all_review_verdict_decisions_per_actor(entries))


class AllReviewVerdictDecisionsPrintStore4013(Protocol):
    def list_review_verdict_decision_events4013(
        self,
    ) -> list[ReviewVerdictDecisionRow4013]: ...


class AllReviewVerdictDecisionsPrintPagesMixin4013:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllReviewVerdictDecisionsPrintStore4013: ...

    def _all_review_verdict_decisions_register4013(
        self,
    ) -> list[ReviewVerdictDecisionRow4013]:
        return self.store.list_review_verdict_decision_events4013()

    def all_review_verdict_decisions_print_page4013(self) -> bytes:
        """Every recorded review verdict decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it records and clears nothing."""
        entries = self._all_review_verdict_decisions_register4013()
        median_text = median_review_verdict_decisions_per_batch_text(entries)
        actor_median_text = median_all_review_verdict_decisions_per_actor_text(entries)
        return kind_decision_print_page(
            entries,
            actions=_ACTIONS4013,
            title="Printable review verdict decisions",
            csv_slug="review-verdict-decisions",
            csv_label="Download review verdict\ndecisions as CSV",
            empty_text="No review verdict decision has been recorded.",
            first_count_label="Recorded",
            second_count_label="Cleared",
            intro=(
                f"Median review verdict decisions per batch: {median_text}\n"
                "(the middle recorded review verdict decision count per\n"
                "batch named in this register, each such batch weighted\n"
                "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical\n"
                "decision count imposed).\n"
                "Median review verdict decisions per actor across batches: "
                f"{actor_median_text} (the middle recorded\n"
                "review verdict decision count per named actor across\n"
                "batches, each such actor weighted equally; a decision\n"
                "with no recorded actor stays outside). Each entry names\n"
                "the batch as recorded now, the recorded detail, and who\n"
                "decided,\n"
                "newest first, read now; printing it records and clears\n"
                "nothing."
            ),
            not_recorded_fallback=True,
        )

    def all_review_verdict_decisions_csv4013(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_review_verdict_decisions_register4013()
        return all_batch_decision_csv(
            entries,
            _ACTIONS4013,
            extra_column=(
                "median_review_verdict_decisions_per_batch",
                median_review_verdict_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_review_verdict_decisions_per_actor",
                    median_all_review_verdict_decisions_per_actor_text(entries),
                ),
            ),
        )
