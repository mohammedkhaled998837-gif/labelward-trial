"""Printable instruction decisions register and CSV.

Both read the same instruction decision events the decisions
recorded, newest first, so the paper register cannot disagree
with the record. The instructions sheet shows current sets and
versions only, and the batch history register covers attaching a
version to a batch, so who created a set or added, activated, or
withdrew a version otherwise leaves no paper trace.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import four_kind_decision_print_page
from .register_csv import action_decision_csv


def median_instruction_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded instruction decision count per actor named
    in the register: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside the median rather than being invented as
    a named actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_instruction_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_instruction_decisions_per_actor(entries))


class InstructionDecisionsPrintStore(Protocol):
    def list_instruction_decision_events(self) -> list[EventRow]: ...


def _instruction_decisions_action3933(event: EventRow) -> str:
    return event["kind"].removeprefix("instruction-")


class InstructionDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> InstructionDecisionsPrintStore: ...

    def _instruction_decisions_register3933(self) -> list[EventRow]:
        return self.store.list_instruction_decision_events()

    def instruction_decisions_print_page(self) -> bytes:
        """Every recorded instruction decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it changes nothing."""
        entries = self._instruction_decisions_register3933()
        median_text = median_instruction_decisions_per_actor_text(entries)
        return four_kind_decision_print_page(
            entries,
            kinds=(
                "instruction-set-created",
                "instruction-version-added",
                "instruction-version-activated",
                "instruction-version-withdrawn",
            ),
            action=_instruction_decisions_action3933,
            empty_row=(
                '<tr><td colspan="4">No instruction decision has '
                "been recorded.</td></tr>"
            ),
            title="Printable instruction decisions",
            nav_block="""\
<p class="no-print"><a href="/instructions">Back to instructions</a>
<a href="/instructions/decisions.csv">Download instruction decisions
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable instruction decisions</h1>
<p>Decisions """,
            count_segments=(
                ". Sets created ",
                ".\nVersions added ",
                ". Activated ",
                ".\nWithdrawn ",
            ),
            tail=(
                f". Median instruction decisions per actor: {median_text}\n"
                "(the middle recorded set-creation/version-addition/\n"
                "activation/withdrawal decision count per actor named\n"
                "in this register, each such actor weighted equally;\n"
                "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
                "count imposed)"
            )
            + """. Each entry names the set or version as
recorded; a version is never edited, so this register keeps who
created, added, put in force, or withdrew each one. The same
recorded entries as the decisions themselves, newest first, read
now; printing it changes nothing.</p>
<table><tr><th>Action</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>""",
        )

    def instruction_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._instruction_decisions_register3933()
        return action_decision_csv(
            entries,
            "detail",
            _instruction_decisions_action3933,
            extra_column=(
                "median_instruction_decisions_per_actor",
                median_instruction_decisions_per_actor_text(entries),
            ),
        )
