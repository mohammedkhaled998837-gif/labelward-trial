"""Printable year-archive decisions register and CSV.

Both read the same year-archive events the decisions recorded
(year archived, retention changed, restore drill, year deleted),
newest first, so the paper register cannot disagree with the
record. The archives register prints current archive and
tombstone rows only, so an earlier retention date, who changed
it and why, and earlier drill results otherwise leave no paper
trace.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import four_kind_decision_print_page
from .register_csv import action_decision_csv

_ACTIONS3944 = {
    "year-archived": "archived",
    "archive-retention-changed": "retention-changed",
    "archive-drill": "drill",
    "year-deleted": "deleted",
}


def median_year_archive_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded year-archive decision count per actor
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


def median_year_archive_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_year_archive_decisions_per_actor(entries))


class YearArchiveDecisionsPrintStore(Protocol):
    def list_year_archive_decision_events(self) -> list[EventRow]: ...


def _year_archive_decisions_action3944(event: EventRow) -> str:
    return _ACTIONS3944.get(event["kind"], event["kind"])


class YearArchiveDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> YearArchiveDecisionsPrintStore: ...

    def _year_archive_decisions_register3944(self) -> list[EventRow]:
        return self.store.list_year_archive_decision_events()

    def year_archive_decisions_print_page(self) -> bytes:
        """Every recorded year-archive decision as a clean printed
        sheet: each entry newest first with the year as recorded;
        no form. Printing it changes nothing."""
        entries = self._year_archive_decisions_register3944()
        median_text = median_year_archive_decisions_per_actor_text(entries)
        return four_kind_decision_print_page(
            entries,
            kinds=(
                "year-archived",
                "archive-retention-changed",
                "archive-drill",
                "year-deleted",
            ),
            action=_year_archive_decisions_action3944,
            empty_row=(
                '<tr><td colspan="4">No year-archive decision has '
                "been recorded.</td></tr>"
            ),
            title="Printable year-archive decisions",
            nav_block="""<p class="no-print"><a href="/periods">Back to periods</a>
<a href="/periods/archive-decisions.csv">Download year-archive
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable year-archive decisions</h1>
<p>Decisions """,
            count_segments=(
                ". Archived ",
                ".\nRetention changed ",
                ". Drills ",
                ".\nDeleted ",
            ),
            tail=f""". Median year-archive decisions per actor: {median_text}
(the middle recorded year archived, retention changed, restore
drill, or year deleted decision count per actor named in this
register, each such actor weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1, no typical decision count imposed). Each
entry names the year as recorded;
changing retention overwrites the date on the archives register,
so this register keeps the earlier date and who changed it. The
same recorded entries as the decisions themselves, newest first,
read now; printing it changes nothing.</p>
<table><tr><th>Action</th><th>Detail (as recorded)</th>
<th>By</th><th>When</th></tr>""",
        )

    def year_archive_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._year_archive_decisions_register3944()
        return action_decision_csv(
            entries,
            "detail",
            _year_archive_decisions_action3944,
            extra_column=(
                "median_year_archive_decisions_per_actor",
                median_year_archive_decisions_per_actor_text(entries),
            ),
        )
