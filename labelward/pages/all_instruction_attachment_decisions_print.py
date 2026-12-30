"""Printable all-batch instruction-attachment decisions register and CSV.

Both read the same instructions-attached and
instructions-detached events the batch screens recorded, across
batches, newest first, so the paper register cannot disagree
with the record. The per-batch instructions history register
covers one batch, so who attached or detached each batch's
instruction version otherwise has no one paper trace across the
whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_instructions import InstructionAttachmentDecisionRow4055
from .register_common import all_action_decision_print_page, decision_csv


def median_instruction_attachment_decisions_per_batch(
    entries: Sequence[InstructionAttachmentDecisionRow4055],
) -> Fraction | None:
    """Median recorded instruction-attachment decision count per
    batch named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded instruction-attachment
    decision is not in the register and is not invented as a
    zero; with no decision at all the median is undefined, never
    0. No typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_instruction_attachment_decisions_per_batch_text(
    entries: Sequence[InstructionAttachmentDecisionRow4055],
) -> str:
    return median_count_text(median_instruction_attachment_decisions_per_batch(entries))


def median_all_instruction_attachment_decisions_per_actor(
    entries: Sequence[InstructionAttachmentDecisionRow4055],
) -> Fraction | None:
    """Median recorded instruction-attachment decision count per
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


def median_all_instruction_attachment_decisions_per_actor_text(
    entries: Sequence[InstructionAttachmentDecisionRow4055],
) -> str:
    return median_count_text(
        median_all_instruction_attachment_decisions_per_actor(entries)
    )


class AllInstructionAttachmentDecisionsPrintStore4055(Protocol):
    def list_instruction_attachment_decision_events4055(
        self,
    ) -> list[InstructionAttachmentDecisionRow4055]: ...


class AllInstructionAttachmentDecisionsPrintPagesMixin4055:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllInstructionAttachmentDecisionsPrintStore4055: ...

    def _all_instruction_attachment_decisions_register4055(
        self,
    ) -> list[InstructionAttachmentDecisionRow4055]:
        return self.store.list_instruction_attachment_decision_events4055()

    def all_instruction_attachment_decisions_print_page4055(self) -> bytes:
        """Every recorded instruction-attachment decision as a
        clean printed sheet: each entry newest first as recorded;
        no form. Printing it attaches and detaches nothing."""
        entries = self._all_instruction_attachment_decisions_register4055()
        median_text = median_instruction_attachment_decisions_per_batch_text(entries)
        actor_median_text = median_all_instruction_attachment_decisions_per_actor_text(
            entries
        )
        return all_action_decision_print_page(
            entries,
            first_action="attached",
            second_action="detached",
            first_count_label="Attached",
            second_count_label="Detached",
            title="Printable instruction-attachment decisions",
            csv_slug="instruction-attachment-decisions",
            csv_label="Download instruction-attachment\ndecisions as CSV",
            empty_text="No instruction-attachment decision has been recorded.",
            intro=(
                f"Median instruction-attachment decisions per batch: {median_text}\n"
                "(the middle recorded attach/detach decision count per\n"
                "batch named in this register, each such batch weighted\n"
                "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical\n"
                "decision count imposed). "
                f"Median instruction-attachment decisions per actor "
                f"across batches: {actor_median_text}\n"
                "(the middle recorded attach/detach decision count per\n"
                "named actor across batches, each such actor weighted\n"
                "equally; a decision with no recorded actor stays "
                "outside). "
                """Each entry
names the batch as recorded now, the action, the recorded detail,
and who decided, newest first, read now; printing it
attaches and detaches nothing."""
            ),
        )

    def all_instruction_attachment_decisions_csv4055(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_instruction_attachment_decisions_register4055()
        return decision_csv(
            entries,
            kind_header="action",
            detail_not_recorded=True,
            extra_column=(
                "median_instruction_attachment_decisions_per_batch",
                median_instruction_attachment_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_instruction_attachment_decisions_per_actor",
                    median_all_instruction_attachment_decisions_per_actor_text(entries),
                ),
            ),
        )
