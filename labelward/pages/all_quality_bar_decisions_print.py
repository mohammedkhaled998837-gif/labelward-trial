"""Printable all-batch quality-bar decisions register and CSV.

Both read the same quality_bar_set and quality_bar_cleared events
the batch screens recorded, across batches, newest first, so the
paper register cannot disagree with the record. The per-batch
quality bar sheet covers one batch, so who set or cleared each
batch's bar otherwise has no one paper trace across the whole
operation. The bar is the lead's own percent, set by name; the
program invents no bar of its own.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import QualityBarDecisionRow4035
from .register_common import all_action_decision_print_page, decision_csv


def median_quality_bar_decisions_per_batch(
    entries: Sequence[QualityBarDecisionRow4035],
) -> Fraction | None:
    """Median recorded quality-bar decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded quality-bar decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented, and no bar is invented either."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_quality_bar_decisions_per_batch_text(
    entries: Sequence[QualityBarDecisionRow4035],
) -> str:
    return median_count_text(median_quality_bar_decisions_per_batch(entries))


def median_all_quality_bar_decisions_per_actor(
    entries: Sequence[QualityBarDecisionRow4035],
) -> Fraction | None:
    """Median recorded quality-bar decision count per named actor
    across batches in the register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median,
    with no actor invented for it; an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is invented, and no bar is invented either."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_quality_bar_decisions_per_actor_text(
    entries: Sequence[QualityBarDecisionRow4035],
) -> str:
    return median_count_text(median_all_quality_bar_decisions_per_actor(entries))


class AllQualityBarDecisionsPrintStore4035(Protocol):
    def list_quality_bar_decision_events4035(
        self,
    ) -> list[QualityBarDecisionRow4035]: ...


class AllQualityBarDecisionsPrintPagesMixin4035:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllQualityBarDecisionsPrintStore4035: ...

    def _all_quality_bar_decisions_register4035(
        self,
    ) -> list[QualityBarDecisionRow4035]:
        return self.store.list_quality_bar_decision_events4035()

    def all_quality_bar_decisions_print_page4035(self) -> bytes:
        """Every recorded quality-bar decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it sets and clears no bar."""
        entries = self._all_quality_bar_decisions_register4035()
        median_text = median_quality_bar_decisions_per_batch_text(entries)
        actor_median_text = median_all_quality_bar_decisions_per_actor_text(entries)
        return all_action_decision_print_page(
            entries,
            first_action="set",
            second_action="cleared",
            first_count_label="Set",
            second_count_label="Cleared",
            title="Printable quality-bar decisions",
            csv_slug="quality-bar-decisions",
            csv_label="Download quality-bar\ndecisions as CSV",
            empty_text="No quality-bar decision has been recorded.",
            intro=f"""Median quality-bar decisions per batch: {median_text}
(the middle recorded quality-bar set/cleared decision count per
batch named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median quality-bar decisions per actor across batches: {actor_median_text}
(the middle recorded quality-bar decision count per named actor
across batches, each such actor weighted equally; a decision
with no recorded actor stays outside). Each entry
names the batch as recorded now, the action, the recorded detail,
and who decided, newest first, read now; printing it sets and
clears no bar.""",
        )

    def all_quality_bar_decisions_csv4035(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_quality_bar_decisions_register4035()
        return decision_csv(
            entries,
            kind_header="action",
            detail_not_recorded=True,
            extra_column=(
                "median_quality_bar_decisions_per_batch",
                median_quality_bar_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_quality_bar_decisions_per_actor",
                    median_all_quality_bar_decisions_per_actor_text(entries),
                ),
            ),
        )
