"""Printable rework queue decisions register and CSV.

Both read the same rework queue history rows the corrections,
withdrawals, and restores recorded, newest first, so the paper
register cannot disagree with the record. The batch rework queue
sheet shows current entries only, so who corrected, withdrew, or
restored an entry and why otherwise leaves no paper trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_rework_queue import ReworkDecisionRow
from .register_common import correction_decision_action, queue_decision_print_page
from .register_csv import correction_decision_csv


def median_rework_queue_decisions_per_batch(
    entries: Sequence[ReworkDecisionRow],
) -> Fraction | None:
    """Median recorded rework queue decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded rework queue decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_rework_queue_decisions_per_batch_text(
    entries: Sequence[ReworkDecisionRow],
) -> str:
    return median_count_text(median_rework_queue_decisions_per_batch(entries))


def median_all_rework_queue_decisions_per_actor(
    entries: Sequence[ReworkDecisionRow],
) -> Fraction | None:
    """Median recorded rework queue decision count per named
    actor across batches: each such actor weighted equally;
    the middle count, or the mean of the two middle counts
    for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor, or a blank one, stays
    outside the median rather than being invented as a named
    actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the
    median is undefined, never 0. No typical decision count
    is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_rework_queue_decisions_per_actor_text(
    entries: Sequence[ReworkDecisionRow],
) -> str:
    return median_count_text(median_all_rework_queue_decisions_per_actor(entries))


class ReworkQueueDecisionsPrintStore(Protocol):
    def list_rework_queue_decision_events(
        self,
    ) -> list[ReworkDecisionRow]: ...


class ReworkQueueDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ReworkQueueDecisionsPrintStore: ...

    def _rework_queue_decisions_register3979(
        self,
    ) -> list[ReworkDecisionRow]:
        return self.store.list_rework_queue_decision_events()

    def rework_queue_decisions_print_page(self) -> bytes:
        """Every recorded rework queue decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it changes nothing."""
        entries = self._rework_queue_decisions_register3979()
        median_text = median_rework_queue_decisions_per_batch_text(entries)
        actor_median_text = median_all_rework_queue_decisions_per_actor_text(entries)
        return queue_decision_print_page(
            entries,
            title="Printable rework queue decisions",
            csv_slug="rework-queue/decisions",
            csv_label="Download rework queue\ndecisions as CSV",
            empty_text="No rework queue decision has been recorded.",
            intro=f"""Median rework queue decisions per batch: {median_text}
(the middle recorded rework queue decision count per batch
named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median rework queue decisions per actor across batches: {actor_median_text}
(the middle recorded rework queue decision count per named
actor across batches, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Each entry names the
batch, the item and the assignee as recorded now, with the old and
new values, the reason, and who decided, newest first, read now;
printing it changes nothing.""",
            subject_header="Item",
            person_header="Assignee",
            subject_key="item",
            person_key="assignee",
            action=correction_decision_action,
        )

    def rework_queue_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._rework_queue_decisions_register3979()
        return correction_decision_csv(
            entries,
            [("item", "item"), ("assignee", "assignee")],
            correction_decision_action,
            extra_column=(
                "median_rework_queue_decisions_per_batch",
                median_rework_queue_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_rework_queue_decisions_per_actor",
                    median_all_rework_queue_decisions_per_actor_text(entries),
                ),
            ),
        )
