"""Printable all-batch reassignment decisions register and CSV.

Both read the same assignment_reassigned / assignment_removed events the
batch screens recorded, across batches, newest first, so the
paper register cannot disagree with the record. The per-batch
reassigned and removed assignments sheets cover one batch each,
so who moved or removed pending work otherwise has no
one paper trace across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import ReassignmentDecisionRow4020
from .register_common import kind_decision_print_page
from .register_csv import all_batch_decision_csv

_ACTIONS4020 = {
    "assignment_reassigned": "reassigned",
    "assignment_removed": "removed",
}


def median_reassignment_decisions_per_batch(
    entries: Sequence[ReassignmentDecisionRow4020],
) -> Fraction | None:
    """Median recorded reassignment decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded reassignment decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_reassignment_decisions_per_batch_text(
    entries: Sequence[ReassignmentDecisionRow4020],
) -> str:
    return median_count_text(median_reassignment_decisions_per_batch(entries))


def median_all_reassignment_decisions_per_actor(
    entries: Sequence[ReassignmentDecisionRow4020],
) -> Fraction | None:
    """Median recorded reassignment decision count per named actor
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


def median_all_reassignment_decisions_per_actor_text(
    entries: Sequence[ReassignmentDecisionRow4020],
) -> str:
    return median_count_text(median_all_reassignment_decisions_per_actor(entries))


class AllReassignmentDecisionsPrintStore4020(Protocol):
    def list_reassignment_decision_events4020(
        self,
    ) -> list[ReassignmentDecisionRow4020]: ...


class AllReassignmentDecisionsPrintPagesMixin4020:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllReassignmentDecisionsPrintStore4020: ...

    def _all_reassignment_decisions_register4020(
        self,
    ) -> list[ReassignmentDecisionRow4020]:
        return self.store.list_reassignment_decision_events4020()

    def all_reassignment_decisions_print_page4020(self) -> bytes:
        """Every recorded reassignment decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it reassigns and removes nothing."""
        entries = self._all_reassignment_decisions_register4020()
        median_text = median_reassignment_decisions_per_batch_text(entries)
        actor_median_text = median_all_reassignment_decisions_per_actor_text(entries)
        return kind_decision_print_page(
            entries,
            actions=_ACTIONS4020,
            title="Printable reassignment decisions",
            csv_slug="reassignment-decisions",
            csv_label="Download reassignment\ndecisions as CSV",
            empty_text="No reassignment decision has been recorded.",
            first_count_label="Reassigned",
            second_count_label="Removed",
            intro=(
                f"Median reassignment decisions per batch: {median_text}\n"
                "(the middle recorded reassignment/removal decision\n"
                "count per batch named in this register, each such\n"
                "batch weighted equally; NIST/SEMATECH e-Handbook\n"
                "1.3.5.1, no typical decision count imposed).\n"
                "Median reassignment decisions per actor across batches: "
                f"{actor_median_text} (the middle recorded\n"
                "reassignment decision count per named actor across batches,\n"
                "each such actor weighted equally; a decision with no\n"
                "recorded actor stays outside). Each entry names the batch\n"
                "as recorded now,\n"
                "the recorded detail, and who decided,\n"
                "newest first, read now; printing it reassigns and removes\n"
                "nothing."
            ),
            not_recorded_fallback=True,
        )

    def all_reassignment_decisions_csv4020(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_reassignment_decisions_register4020()
        return all_batch_decision_csv(
            entries,
            _ACTIONS4020,
            extra_column=(
                "median_reassignment_decisions_per_batch",
                median_reassignment_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_reassignment_decisions_per_actor",
                    median_all_reassignment_decisions_per_actor_text(entries),
                ),
            ),
        )
