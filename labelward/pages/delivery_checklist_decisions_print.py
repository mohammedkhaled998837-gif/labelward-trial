"""Printable delivery checklist decisions register and CSV.

Both read the same delivery checklist history rows the item
corrections, withdrawals, and restores recorded, newest first, so
the paper register cannot disagree with the record. The batch
delivery checklist sheet shows current items only, so who
corrected, withdrew, or restored an item and why otherwise leaves
no paper trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_delivery_checklist import ChecklistDecisionRow
from .register_common import (
    correction_decision_action,
    correction_decision_print_page,
)
from .register_csv import correction_decision_csv


def median_delivery_checklist_decisions_per_batch(
    entries: Sequence[ChecklistDecisionRow],
) -> Fraction | None:
    """Median recorded delivery checklist decision count per
    batch named in the register: each such batch weighted
    equally (batch names are unique, so counting by the printed
    name counts batches); the middle count, or the mean of the
    two middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded delivery checklist
    decision is not in the register and is not invented as a
    zero; with no decision at all the median is undefined,
    never 0. No typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_delivery_checklist_decisions_per_batch_text(
    entries: Sequence[ChecklistDecisionRow],
) -> str:
    return median_count_text(median_delivery_checklist_decisions_per_batch(entries))


def median_all_delivery_checklist_decisions_per_actor(
    entries: Sequence[ChecklistDecisionRow],
) -> Fraction | None:
    """Median recorded delivery checklist decision count per
    named actor across batches in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median, with no actor invented for it; an actor with no
    recorded decision is not invented as a zero; with no named
    actor at all the median is undefined, never 0. No typical
    decision count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_delivery_checklist_decisions_per_actor_text(
    entries: Sequence[ChecklistDecisionRow],
) -> str:
    return median_count_text(median_all_delivery_checklist_decisions_per_actor(entries))


class DeliveryChecklistDecisionsPrintStore(Protocol):
    def list_delivery_checklist_decision_events(
        self,
    ) -> list[ChecklistDecisionRow]: ...


class DeliveryChecklistDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> DeliveryChecklistDecisionsPrintStore: ...

    def _delivery_checklist_decisions_register3976(
        self,
    ) -> list[ChecklistDecisionRow]:
        return self.store.list_delivery_checklist_decision_events()

    def delivery_checklist_decisions_print_page(self) -> bytes:
        """Every recorded delivery checklist decision as a clean
        printed sheet: each entry newest first as recorded; no
        form. Printing it changes nothing."""
        entries = self._delivery_checklist_decisions_register3976()
        median_text = median_delivery_checklist_decisions_per_batch_text(entries)
        actor_median_text = median_all_delivery_checklist_decisions_per_actor_text(
            entries
        )
        return correction_decision_print_page(
            entries,
            title="Printable delivery checklist decisions",
            csv_slug="delivery-checklist/decisions",
            csv_label="Download delivery\nchecklist decisions as CSV",
            empty_text="No delivery checklist decision has been recorded.",
            intro=f"""Median delivery checklist decisions per batch: {median_text}
(the middle recorded delivery checklist decision count per batch
named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median delivery checklist decisions per actor across batches: {actor_median_text}
(the middle recorded delivery checklist decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names the
batch and the item as recorded now, with the old and new values,
the reason, and who decided, newest first, read now; printing it
changes nothing.""",
            subject_header="Item",
            subject=lambda e: e["item"],
            action=correction_decision_action,
        )

    def delivery_checklist_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._delivery_checklist_decisions_register3976()
        return correction_decision_csv(
            entries,
            [("item", "item")],
            correction_decision_action,
            extra_column=(
                "median_delivery_checklist_decisions_per_batch",
                median_delivery_checklist_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_delivery_checklist_decisions_per_actor",
                    median_all_delivery_checklist_decisions_per_actor_text(entries),
                ),
            ),
        )
