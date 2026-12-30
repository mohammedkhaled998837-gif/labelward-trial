"""Printable quiz decisions register sheet and CSV.

Both read the same quiz_created / quiz_attempt / quiz_withdrawn /
quiz_restored events the store writes on the Guideline quiz
screen, newest first, so the paper register cannot disagree with
the screen; the quiz sheets show current standing only, and
restoring a quiz, question, or attempt clears its withdrawn
fields, so past decisions otherwise vanish from every screen.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import decision_event_csv, four_kind_decision_print_page

_DECISION3931 = {
    "quiz_created": "created",
    "quiz_attempt": "attempt",
    "quiz_withdrawn": "withdrawn",
    "quiz_restored": "restored",
}


def median_quiz_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded quiz decision count per actor named in
    the register: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside the median rather than being invented as
    a named actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_quiz_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_quiz_decisions_per_actor(entries))


class QuizDecisionsPrintStore(Protocol):
    def list_quiz_decision_events(self) -> list[EventRow]: ...


class QuizDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> QuizDecisionsPrintStore: ...

    def _quiz_decisions_register3931(self) -> list[EventRow]:
        return self.store.list_quiz_decision_events()

    def quiz_decisions_print_page(self) -> bytes:
        """Every quiz creation, attempt, withdrawal, and restore
        as a clean printed sheet, newest first; no form. Printing
        it creates, withdraws, and restores nothing."""
        entries = self._quiz_decisions_register3931()
        median_text = median_quiz_decisions_per_actor_text(entries)
        return four_kind_decision_print_page(
            entries,
            kinds=(
                "quiz_created",
                "quiz_attempt",
                "quiz_withdrawn",
                "quiz_restored",
            ),
            action=lambda e: _DECISION3931.get(e["kind"], e["kind"]),
            empty_row=(
                '<tr><td colspan="4">No quiz has been created, '
                "attempted, withdrawn, or restored yet.</td></tr>"
            ),
            title="Printable quiz decisions",
            nav_block="""<p class="no-print"><a href="/quiz">Back to Guideline quiz</a>
<a href="/quiz/decisions.csv">Download quiz decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable quiz decisions</h1>
<p>Decisions """,
            count_segments=(
                ": created ",
                " ·\nattempts ",
                " ·\nwithdrawn ",
                " · restored ",
            ),
            tail=f""".
Median quiz decisions per actor: {median_text}
(the middle recorded quiz created/attempt/withdrawn/restored
decision count per actor named in this register, each such
actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical decision count imposed).
Every quiz creation, attempt, withdrawal, and restore stays on
record here, newest first, read now. Printing it creates,
withdraws, and restores nothing.</p>
<table><tr><th>Decision</th><th>Quiz (as recorded)</th>
<th>By</th><th>When</th></tr>""",
        )

    def quiz_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._quiz_decisions_register3931()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3931.get(kind, kind),
            extra_column=(
                "median_quiz_decisions_per_actor",
                median_quiz_decisions_per_actor_text(entries),
            ),
        )
