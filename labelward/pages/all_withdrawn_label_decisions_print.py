"""Printable all-batch withdrawn-label decisions register and CSV.

Both read the same label_withdrawn events the batch screens
recorded, across batches, newest first, so the paper register
cannot disagree with the record. The per-batch withdrawn labels
sheet covers one batch, so who withdrew each submitted label
otherwise has no one paper trace across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_admin_types import WithdrawnLabelDecisionRow4014
from .register_common import all_batch_decision_print_page, decision_csv


def median_withdrawn_label_decisions_per_batch(
    entries: Sequence[WithdrawnLabelDecisionRow4014],
) -> Fraction | None:
    """Median recorded withdrawn-label decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded withdrawal is not in
    the register and is not invented as a zero; with no
    decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_withdrawn_label_decisions_per_batch_text(
    entries: Sequence[WithdrawnLabelDecisionRow4014],
) -> str:
    return median_count_text(median_withdrawn_label_decisions_per_batch(entries))


def median_all_withdrawn_label_decisions_per_actor(
    entries: Sequence[WithdrawnLabelDecisionRow4014],
) -> Fraction | None:
    """Median recorded withdrawn-label decision count per named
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


def median_all_withdrawn_label_decisions_per_actor_text(
    entries: Sequence[WithdrawnLabelDecisionRow4014],
) -> str:
    return median_count_text(median_all_withdrawn_label_decisions_per_actor(entries))


class AllWithdrawnLabelDecisionsPrintStore4014(Protocol):
    def list_withdrawn_label_decision_events4014(
        self,
    ) -> list[WithdrawnLabelDecisionRow4014]: ...


class AllWithdrawnLabelDecisionsPrintPagesMixin4014:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllWithdrawnLabelDecisionsPrintStore4014: ...

    def _all_withdrawn_label_decisions_register4014(
        self,
    ) -> list[WithdrawnLabelDecisionRow4014]:
        return self.store.list_withdrawn_label_decision_events4014()

    def all_withdrawn_label_decisions_print_page4014(self) -> bytes:
        """Every recorded label withdrawal as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it withdraws nothing."""
        entries = self._all_withdrawn_label_decisions_register4014()
        median_text = median_withdrawn_label_decisions_per_batch_text(entries)
        actor_median_text = median_all_withdrawn_label_decisions_per_actor_text(entries)
        return all_batch_decision_print_page(
            entries,
            title="Printable withdrawn-label decisions",
            csv_slug="withdrawn-label-decisions",
            csv_label="Download withdrawn-label\ndecisions as CSV",
            empty_text="No label withdrawal has been recorded.",
            intro=f"""Median withdrawn-label decisions per batch: {median_text}
(the middle recorded withdrawal decision count per batch named
in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median withdrawn-label decisions per actor across batches: {actor_median_text}
(the middle recorded withdrawn-label decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names the batch as
recorded now, the recorded detail, and who withdrew the label,
newest first, read now; a withdrawn answer stays in history and
printing it withdraws nothing.""",
            table_head="""<th>Batch</th><th>Detail (as recorded)</th>
<th>Withdrawn by</th><th>When</th>""",
        )

    def all_withdrawn_label_decisions_csv4014(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_withdrawn_label_decisions_register4014()
        return decision_csv(
            entries,
            extra_column=(
                "median_withdrawn_label_decisions_per_batch",
                median_withdrawn_label_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_withdrawn_label_decisions_per_actor",
                    median_all_withdrawn_label_decisions_per_actor_text(entries),
                ),
            ),
        )
