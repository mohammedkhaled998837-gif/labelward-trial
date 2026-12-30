"""Printable backup decisions register sheet and CSV.

Both read the same backup-created / backup-restored events the
store writes when a backup is created or restored on the Backup
screen, newest first, so the paper register cannot disagree with
the screen; the backups sheet lists files in an entered folder
only, so past create/restore decisions otherwise sit inside the
global event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import decision_event_csv, two_kind_decision_print_page

_DECISION3921 = {
    "backup-created": "created",
    "backup-restored": "restored",
}


def median_backup_decisions_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded backup decision count per actor named in
    the register: each such actor weighted equally; the middle
    count, or the mean of the two middle counts for an even actor
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). A decision with no recorded
    actor stays outside the median rather than being invented as
    a named actor, and an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_backup_decisions_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_backup_decisions_per_actor(entries))


class BackupDecisionsPrintStore(Protocol):
    def list_backup_events(self) -> list[EventRow]: ...


class BackupDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> BackupDecisionsPrintStore: ...

    def _backup_decisions_register3921(self) -> list[EventRow]:
        return self.store.list_backup_events()

    def backup_decisions_print_page(self) -> bytes:
        """Every backup creation/restore as a clean printed
        sheet, newest first; no form. Printing it creates and
        restores nothing."""
        entries = self._backup_decisions_register3921()
        median_text = median_backup_decisions_per_actor_text(entries)
        return two_kind_decision_print_page(
            entries,
            action_labels=_DECISION3921,
            first_kind="backup-created",
            empty_text="No backup has been created or restored yet.",
            title="Printable backup decisions",
            nav_block=(
                '<a href="/backup">Back to Backup</a>\n'
                '<a href="/backup/decisions.csv">Download backup '
                "decisions as CSV</a>"
            ),
            total_label="Decisions",
            first_label="created",
            second_label="restored",
            intro=(
                f"Median backup decisions per actor: {median_text}\n"
                "(the middle recorded backup created/restored decision "
                "count per\nactor named in this register, each such "
                "actor weighted equally;\nNIST/SEMATECH e-Handbook "
                "1.3.5.1, no typical decision count\nimposed). Every "
                "backup creation and restore stays on record "
                "here, newest\nfirst, read now. Printing it creates "
                "and restores nothing."
            ),
            first_header="Decision",
            detail_header="Backup (as recorded)",
        )

    def backup_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        entries = self._backup_decisions_register3921()
        return decision_event_csv(
            entries,
            ["decision", "detail", "by", "when"],
            lambda kind: _DECISION3921.get(kind, kind),
            extra_column=(
                "median_backup_decisions_per_actor",
                median_backup_decisions_per_actor_text(entries),
            ),
        )
