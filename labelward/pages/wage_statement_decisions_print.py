"""Printable wage statement decisions register sheet and CSV.

Both read the same wage_statement_created /
wage_statement_cancelled / wage_statement_restored events the
store writes when a pay statement is created, cancelled or
restored on the Hours and pay screen, newest first, so the paper
register cannot disagree with the screen; that list shows the
standing only, and restoring clears the cancelled fields, so past
decisions otherwise sit inside the global event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_event_csv

_DECISION3899 = {
    "wage_statement_created": "created",
    "wage_statement_cancelled": "cancelled",
    "wage_statement_restored": "restored",
}


def median_wage_statement_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded wage statement decision count per actor
    named in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A decision with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_wage_statement_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_wage_statement_decisions_per_actor(entries))


class WageStatementDecisionsPrintStore(Protocol):
    def list_wage_statement_events(self) -> list[EventRow]: ...


class WageStatementDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> WageStatementDecisionsPrintStore: ...

    def _wage_statement_decisions3899(self) -> list[EventRow]:
        return self.store.list_wage_statement_events()

    def wage_statement_decisions_print_page(self) -> bytes:
        """Every created/cancelled/restored pay statement as a
        clean printed sheet, newest first; no form. Printing it
        creates, cancels and restores nothing."""
        decisions = self._wage_statement_decisions3899()
        created = sum(1 for e in decisions if e["kind"] == "wage_statement_created")
        cancelled = sum(1 for e in decisions if e["kind"] == "wage_statement_cancelled")
        restored = len(decisions) - created - cancelled
        median_text = median_wage_statement_decisions_per_actor_text(decisions)
        rows = (
            "".join(
                f"<tr><td>{esc(_DECISION3899.get(e['kind'], e['kind']))}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in decisions
            )
            or '<tr><td colspan="4">No wage statement has been '
            "created, cancelled or restored yet.</td></tr>"
        )
        body = (
            print_head("Printable wage statement decisions", "56rem")
            + f"""<p class="no-print"><a href="/wages">Back to Hours and pay</a>
<a href="/wages/decisions.csv">Download wage statement
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable wage statement decisions</h1>
<p>Decisions {len(decisions)}: created {created} · cancelled {cancelled}
· restored {restored}.
Median wage statement decisions per actor: {median_text}
(the middle recorded wage statement
created/cancelled/restored decision count per actor named in
this register, each such actor weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Restoring a statement clears its cancelled
fields on the list; every decision stays on record here, newest
first, read now. Printing it creates, cancels and restores
nothing.</p>
<table><tr><th>Decision</th><th>Statement (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def wage_statement_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._wage_statement_decisions3899()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3899.get(kind, kind),
            extra_column=(
                "median_wage_statement_decisions_per_actor",
                median_wage_statement_decisions_per_actor_text(entries),
            ),
        )
