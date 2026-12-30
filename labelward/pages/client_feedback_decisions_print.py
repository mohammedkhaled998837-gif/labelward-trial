"""Printable client feedback decisions register and CSV.

Both read the same client feedback history rows the corrections,
withdrawals, and restores recorded, newest first, so the paper
register cannot disagree with the record. The batch feedback sheet
shows current standing only, so who corrected, withdrew, or
restored an item and why otherwise leaves no paper trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_client_feedback import FeedbackDecisionRow
from .register_common import (
    correction_decision_action,
    correction_decision_print_page,
)
from .register_csv import correction_decision_csv


def median_client_feedback_decisions_per_batch(
    entries: Sequence[FeedbackDecisionRow],
) -> Fraction | None:
    """Median recorded client feedback decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded client feedback decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_client_feedback_decisions_per_batch_text(
    entries: Sequence[FeedbackDecisionRow],
) -> str:
    return median_count_text(median_client_feedback_decisions_per_batch(entries))


def median_all_client_feedback_decisions_per_actor(
    entries: Sequence[FeedbackDecisionRow],
) -> Fraction | None:
    """Median recorded client feedback decision count per named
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


def median_all_client_feedback_decisions_per_actor_text(
    entries: Sequence[FeedbackDecisionRow],
) -> str:
    return median_count_text(median_all_client_feedback_decisions_per_actor(entries))


class ClientFeedbackDecisionsPrintStore(Protocol):
    def list_client_feedback_decision_events(
        self,
    ) -> list[FeedbackDecisionRow]: ...


class ClientFeedbackDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ClientFeedbackDecisionsPrintStore: ...

    def _client_feedback_decisions_register3949(
        self,
    ) -> list[FeedbackDecisionRow]:
        return self.store.list_client_feedback_decision_events()

    def client_feedback_decisions_print_page(self) -> bytes:
        """Every recorded client feedback decision as a clean
        printed sheet: each entry newest first as recorded; no
        form. Printing it changes nothing."""
        entries = self._client_feedback_decisions_register3949()
        median_text = median_client_feedback_decisions_per_batch_text(entries)
        actor_median_text = median_all_client_feedback_decisions_per_actor_text(entries)
        return correction_decision_print_page(
            entries,
            title="Printable client feedback decisions",
            csv_slug="client-feedback/decisions",
            csv_label="Download client feedback\ndecisions as CSV",
            empty_text="No client feedback decision has been recorded.",
            intro=f"""Median client feedback decisions per batch: {median_text}
(the middle recorded
correction/withdrawal/restore decision count per batch named
in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Median client feedback decisions per actor across batches: {actor_median_text}
(the middle recorded correction/withdrawal/restore decision
count per named actor across batches, each such actor weighted
equally; NIST/SEMATECH e-Handbook 1.3.5.1, a decision with no
recorded actor outside and no typical decision count imposed).
Each entry names the
batch and the feedback reference as recorded now, with the old and
new values, the reason, and who decided, newest first, read now;
printing it changes nothing.""",
            subject_header="Reference",
            subject=lambda e: e["reference"],
            action=correction_decision_action,
        )

    def client_feedback_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._client_feedback_decisions_register3949()
        return correction_decision_csv(
            entries,
            [("reference", "reference")],
            correction_decision_action,
            extra_column=(
                "median_client_feedback_decisions_per_batch",
                median_client_feedback_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_client_feedback_decisions_per_actor",
                    median_all_client_feedback_decisions_per_actor_text(entries),
                ),
            ),
        )
