"""Printable all-batch rework-note edit decisions register and CSV.

Both read the same rework_note_edited events the batch screens
recorded, across batches, newest first, so the paper register
cannot disagree with the record. The per-batch rework note edits
sheet covers one batch, so who edited each send-back note
otherwise has no one paper trace across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_admin_types import ReworkNoteDecisionRow4038
from .register_common import all_batch_decision_print_page, decision_csv


def median_rework_note_decisions_per_batch(
    entries: Sequence[ReworkNoteDecisionRow4038],
) -> Fraction | None:
    """Median recorded rework-note decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded rework-note decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented."""
    counts = sorted(Counter(entry["batch_name"] for entry in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_rework_note_decisions_per_batch_text(
    entries: Sequence[ReworkNoteDecisionRow4038],
) -> str:
    median = median_rework_note_decisions_per_batch(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_rework_note_decisions_per_actor(
    entries: Sequence[ReworkNoteDecisionRow4038],
) -> Fraction | None:
    """Median recorded rework-note decision count per named actor
    across batches: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside rather than being invented as a named
    actor, and an actor with no recorded decision is not invented
    as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is invented."""
    counts = sorted(
        Counter(
            actor for e in entries if (actor := (e["actor"] or "").strip())
        ).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_rework_note_decisions_per_actor_text(
    entries: Sequence[ReworkNoteDecisionRow4038],
) -> str:
    median = median_all_rework_note_decisions_per_actor(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


class AllReworkNoteDecisionsPrintStore4038(Protocol):
    def list_rework_note_decision_events4038(
        self,
    ) -> list[ReworkNoteDecisionRow4038]: ...


class AllReworkNoteDecisionsPrintPagesMixin4038:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllReworkNoteDecisionsPrintStore4038: ...

    def _all_rework_note_decisions_register4038(
        self,
    ) -> list[ReworkNoteDecisionRow4038]:
        return self.store.list_rework_note_decision_events4038()

    def all_rework_note_decisions_print_page4038(self) -> bytes:
        """Every recorded rework note edit as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it edits no note."""
        entries = self._all_rework_note_decisions_register4038()
        median_text = median_rework_note_decisions_per_batch_text(entries)
        actor_median_text = median_all_rework_note_decisions_per_actor_text(entries)
        return all_batch_decision_print_page(
            entries,
            title="Printable rework-note decisions",
            csv_slug="rework-note-decisions",
            csv_label="Download rework-note\ndecisions as CSV",
            empty_text="No rework note edit has been recorded.",
            intro=(
                f"Median rework-note decisions per batch: {median_text}\n"
                "(the middle recorded rework-note edit decision\n"
                "count per batch named in this register, each such\n"
                "batch weighted equally; NIST/SEMATECH e-Handbook\n"
                "1.3.5.1, no typical decision count imposed).\n"
                "Median rework-note decisions per actor across batches: "
                f"{actor_median_text}\n"
                "(the middle recorded decision count per named actor,\n"
                "each such actor weighted equally; a decision with no\n"
                "recorded actor stays outside). "
                """Each entry
names the batch as recorded now, the recorded detail with the note
before and after, and who edited it, newest first, read now;
printing it edits no note."""
            ),
            table_head="""<th>Batch</th>
<th>Detail (as recorded)</th><th>By</th><th>When</th>""",
        )

    def all_rework_note_decisions_csv4038(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_rework_note_decisions_register4038()
        return decision_csv(
            entries,
            extra_columns=(
                (
                    "median_rework_note_decisions_per_batch",
                    median_rework_note_decisions_per_batch_text(entries),
                ),
                (
                    "median_all_rework_note_decisions_per_actor",
                    median_all_rework_note_decisions_per_actor_text(entries),
                ),
            ),
        )
