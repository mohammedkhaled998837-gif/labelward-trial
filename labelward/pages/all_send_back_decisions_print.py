"""Printable all-batch send-back decisions register and CSV.

Both read the same rework_requested / rework_recalled events the
batch screens recorded, across batches, newest first, so the
paper register cannot disagree with the record. The per-batch
send-backs and recalled send-backs sheets cover one batch each,
so who sent work back or recalled it and why otherwise has no
one paper trace across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import SendBackDecisionRow4000
from .register_common import kind_decision_print_page
from .register_csv import all_batch_decision_csv

_ACTIONS4000 = {
    "rework_requested": "sent_back",
    "rework_recalled": "recalled",
}


def median_send_back_decisions_per_batch(
    entries: Sequence[SendBackDecisionRow4000],
) -> Fraction | None:
    """Median recorded send-back decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded send-back decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_send_back_decisions_per_batch_text(
    entries: Sequence[SendBackDecisionRow4000],
) -> str:
    return median_count_text(median_send_back_decisions_per_batch(entries))


def median_all_send_back_decisions_per_actor(
    entries: Sequence[SendBackDecisionRow4000],
) -> Fraction | None:
    """Median recorded send-back decision count per named actor
    across batches in the register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median,
    with no actor invented for it; an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_send_back_decisions_per_actor_text(
    entries: Sequence[SendBackDecisionRow4000],
) -> str:
    return median_count_text(median_all_send_back_decisions_per_actor(entries))


class AllSendBackDecisionsPrintStore4000(Protocol):
    def list_send_back_decision_events4000(
        self,
    ) -> list[SendBackDecisionRow4000]: ...


class AllSendBackDecisionsPrintPagesMixin4000:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllSendBackDecisionsPrintStore4000: ...

    def _all_send_back_decisions_register4000(
        self,
    ) -> list[SendBackDecisionRow4000]:
        return self.store.list_send_back_decision_events4000()

    def all_send_back_decisions_print_page4000(self) -> bytes:
        """Every recorded send-back decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it sends back and recalls nothing."""
        entries = self._all_send_back_decisions_register4000()
        median_text = median_send_back_decisions_per_batch_text(entries)
        actor_median_text = median_all_send_back_decisions_per_actor_text(entries)
        return kind_decision_print_page(
            entries,
            actions=_ACTIONS4000,
            title="Printable send-back decisions",
            csv_slug="send-back-decisions",
            csv_label="Download send-back\ndecisions as CSV",
            empty_text="No send-back decision has been recorded.",
            first_count_label="Sent back",
            second_count_label="Recalled",
            intro=(
                f"Median send-back decisions per batch: {median_text}\n"
                "(the middle recorded send-back/recall decision count\n"
                "per batch named in this register, each such batch\n"
                "weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no\n"
                "typical decision count imposed).\n"
                "Median send-back decisions per actor across batches: "
                f"{actor_median_text} (the middle recorded\n"
                "send-back decision count per named actor across batches,\n"
                "each such actor weighted equally; a decision with no\n"
                "recorded actor stays outside). Each entry names the batch\n"
                "as recorded now,\n"
                "the recorded detail with the written note, and who decided,\n"
                "newest first, read now; printing it sends back and recalls\n"
                "nothing."
            ),
            not_recorded_fallback=True,
        )

    def all_send_back_decisions_csv4000(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_send_back_decisions_register4000()
        return all_batch_decision_csv(
            entries,
            _ACTIONS4000,
            extra_column=(
                "median_send_back_decisions_per_batch",
                median_send_back_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_send_back_decisions_per_actor",
                    median_all_send_back_decisions_per_actor_text(entries),
                ),
            ),
        )
