"""Printable all-batch task exclusion decisions register and CSV.

Both read the same task_excluded / task_unexcluded events the batch
screens recorded, across batches, newest first, so the paper
register cannot disagree with the record. The per-batch task
exclusions sheet covers one batch only, so who excluded a task or
brought it back and why otherwise has no one paper trace across the
whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import ExclusionDecisionRow4008
from .register_common import kind_decision_print_page
from .register_csv import all_batch_decision_csv

_ACTIONS4008 = {
    "task_excluded": "excluded",
    "task_unexcluded": "unexcluded",
}


def median_exclusion_decisions_per_batch(
    entries: Sequence[ExclusionDecisionRow4008],
) -> Fraction | None:
    """Median recorded exclusion decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded exclusion decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_exclusion_decisions_per_batch_text(
    entries: Sequence[ExclusionDecisionRow4008],
) -> str:
    return median_count_text(median_exclusion_decisions_per_batch(entries))


def median_all_exclusion_decisions_per_actor(
    entries: Sequence[ExclusionDecisionRow4008],
) -> Fraction | None:
    """Median recorded exclusion decision count per named actor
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


def median_all_exclusion_decisions_per_actor_text(
    entries: Sequence[ExclusionDecisionRow4008],
) -> str:
    return median_count_text(median_all_exclusion_decisions_per_actor(entries))


class AllExclusionDecisionsPrintStore4008(Protocol):
    def list_exclusion_decision_events4008(
        self,
    ) -> list[ExclusionDecisionRow4008]: ...


class AllExclusionDecisionsPrintPagesMixin4008:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllExclusionDecisionsPrintStore4008: ...

    def _all_exclusion_decisions_register4008(
        self,
    ) -> list[ExclusionDecisionRow4008]:
        return self.store.list_exclusion_decision_events4008()

    def all_exclusion_decisions_print_page4008(self) -> bytes:
        """Every recorded exclusion decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it excludes and un-excludes nothing."""
        entries = self._all_exclusion_decisions_register4008()
        median_text = median_exclusion_decisions_per_batch_text(entries)
        actor_median_text = median_all_exclusion_decisions_per_actor_text(entries)
        return kind_decision_print_page(
            entries,
            actions=_ACTIONS4008,
            title="Printable exclusion decisions",
            csv_slug="exclusion-decisions",
            csv_label="Download exclusion\ndecisions as CSV",
            empty_text="No exclusion decision has been recorded.",
            first_count_label="Excluded",
            second_count_label="Unexcluded",
            intro=(
                f"Median exclusion decisions per batch: {median_text}\n"
                "(the middle recorded exclusion/un-exclusion\n"
                "decision count per batch named in this register, each such\n"
                "batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no\n"
                "typical decision count imposed).\n"
                "Median exclusion decisions per actor across batches: "
                f"{actor_median_text} (the middle recorded\n"
                "exclusion decision count per named actor across batches,\n"
                "each such actor weighted equally; a decision with no\n"
                "recorded actor stays outside). Each entry names the batch\n"
                "as recorded\n"
                "now, the recorded detail with the written reason, and who decided,\n"
                "newest first, read now; printing it excludes and un-excludes\n"
                "nothing."
            ),
            not_recorded_fallback=False,
        )

    def all_exclusion_decisions_csv4008(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_exclusion_decisions_register4008()
        return all_batch_decision_csv(
            entries,
            _ACTIONS4008,
            actor_not_recorded=False,
            extra_column=(
                "median_exclusion_decisions_per_batch",
                median_exclusion_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_exclusion_decisions_per_actor",
                    median_all_exclusion_decisions_per_actor_text(entries),
                ),
            ),
        )
