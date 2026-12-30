"""Printable all-batch acceptance decisions register and CSV.

Both read the same accepted_single / accept_single_undone events
the batch screens recorded, across batches, newest first, so the
paper register cannot disagree with the record. The per-batch
acceptance decisions sheet covers one batch only, so who accepted
or undid a single label and why otherwise has no one paper trace
across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import AcceptanceDecisionRow3981
from .register_common import kind_decision_print_page
from .register_csv import all_batch_decision_csv

_ACTIONS3981 = {
    "accepted_single": "accepted",
    "accept_single_undone": "undone",
}


def median_acceptance_decisions_per_batch(
    entries: Sequence[AcceptanceDecisionRow3981],
) -> Fraction | None:
    """Median recorded acceptance decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded decision is not in the register and is not
    invented as a zero; with no decision at all the median is
    undefined, never 0. No typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_acceptance_decisions_per_batch_text(
    entries: Sequence[AcceptanceDecisionRow3981],
) -> str:
    return median_count_text(median_acceptance_decisions_per_batch(entries))


def median_all_acceptance_decisions_per_actor(
    entries: Sequence[AcceptanceDecisionRow3981],
) -> Fraction | None:
    """Median recorded acceptance decision count per named actor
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


def median_all_acceptance_decisions_per_actor_text(
    entries: Sequence[AcceptanceDecisionRow3981],
) -> str:
    return median_count_text(median_all_acceptance_decisions_per_actor(entries))


class AllAcceptanceDecisionsPrintStore(Protocol):
    def list_acceptance_decision_events(
        self,
    ) -> list[AcceptanceDecisionRow3981]: ...


class AllAcceptanceDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllAcceptanceDecisionsPrintStore: ...

    def _all_acceptance_decisions_register3981(
        self,
    ) -> list[AcceptanceDecisionRow3981]:
        return self.store.list_acceptance_decision_events()

    def all_acceptance_decisions_print_page(self) -> bytes:
        """Every recorded acceptance decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it accepts and undoes nothing."""
        entries = self._all_acceptance_decisions_register3981()
        median_text = median_acceptance_decisions_per_batch_text(entries)
        actor_median_text = median_all_acceptance_decisions_per_actor_text(entries)
        return kind_decision_print_page(
            entries,
            actions=_ACTIONS3981,
            title="Printable acceptance decisions",
            csv_slug="acceptance-decisions",
            csv_label="Download acceptance\ndecisions as CSV",
            empty_text="No acceptance decision has been recorded.",
            first_count_label="Accepted",
            second_count_label="Undone",
            intro=(
                f"Median acceptance decisions per batch: {median_text}\n"
                "(the middle recorded acceptance decision count per batch\n"
                "named in this register, each such batch weighted equally;\n"
                "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
                "count imposed).\n"
                "Median acceptance decisions per actor across batches: "
                f"{actor_median_text} (the middle recorded\n"
                "acceptance decision count per named actor across batches,\n"
                "each such actor weighted equally; a decision with no\n"
                "recorded actor stays outside). Each entry names the batch\n"
                "as recorded now,\n"
                "the recorded detail with the written reason, and who decided,\n"
                "newest first, read now; printing it accepts and undoes\n"
                "nothing."
            ),
            not_recorded_fallback=False,
        )

    def all_acceptance_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_acceptance_decisions_register3981()
        return all_batch_decision_csv(
            entries,
            _ACTIONS3981,
            actor_not_recorded=False,
            extra_column=(
                "median_acceptance_decisions_per_batch",
                median_acceptance_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_acceptance_decisions_per_actor",
                    median_all_acceptance_decisions_per_actor_text(entries),
                ),
            ),
        )
