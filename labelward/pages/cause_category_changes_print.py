"""Printable cause-category changes register sheet and CSV.

Both read the same cause-category-renamed /
cause-category-removed events the store writes when a category
is renamed or removed on the Repeated errors screen, newest
first, so the paper register cannot disagree with the screen;
the standing cause-category register shows current names only,
renaming overwrites the old name and removing deletes the row,
so past changes otherwise sit inside the global event log.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_admin_types import EventRow
from .register_common import decision_event_csv, two_kind_decision_print_page

_CHANGE3904 = {
    "cause-category-renamed": "renamed",
    "cause-category-removed": "removed",
}


def median_cause_category_changes_per_actor(
    entries: Sequence[EventRow],
) -> Fraction | None:
    """Median recorded cause-category change count per actor
    named in the register: each such actor weighted equally; the
    middle count, or the mean of the two middle counts for an
    even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A change with no
    recorded actor stays outside the median rather than being
    invented as a named actor, and an actor with no recorded
    change is not invented as a zero; with no named actor at all
    the median is undefined, never 0. No typical change count is
    imposed."""
    return median_per_name((entry["actor"] for entry in entries), strip_names=False)


def median_cause_category_changes_per_actor_text(
    entries: Sequence[EventRow],
) -> str:
    return median_count_text(median_cause_category_changes_per_actor(entries))


class CauseCategoryChangesPrintStore(Protocol):
    def list_cause_category_events(self) -> list[EventRow]: ...


class CauseCategoryChangesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> CauseCategoryChangesPrintStore: ...

    def _cause_category_changes3904(self) -> list[EventRow]:
        return self.store.list_cause_category_events()

    def cause_category_changes_print_page(self) -> bytes:
        """Every renamed/removed cause category as a clean
        printed sheet, newest first; no form. Printing it
        renames and removes nothing."""
        entries = self._cause_category_changes3904()
        median_text = median_cause_category_changes_per_actor_text(entries)
        return two_kind_decision_print_page(
            entries,
            action_labels=_CHANGE3904,
            first_kind="cause-category-renamed",
            empty_text="No cause category has been renamed or removed yet.",
            title="Printable cause-category changes",
            nav_block=(
                '<a href="/errors">Back to Repeated errors</a>\n'
                '<a href="/errors/category-changes.csv">Download '
                "cause-category\nchanges as CSV</a>"
            ),
            total_label="Changes",
            first_label="renamed",
            second_label="removed",
            intro=(
                f"Median cause-category changes per actor: {median_text}\n"
                "(the middle recorded cause-category renamed/removed "
                "change count\nper actor named in this register, each "
                "such actor weighted equally;\nNIST/SEMATECH e-Handbook "
                "1.3.5.1, no typical change count imposed). "
                "Renaming a category replaces its standing name and "
                "removing it\ndeletes it from the register; every "
                "change stays on record\nhere, newest first, read "
                "now. Printing it renames and removes\nnothing."
            ),
            first_header="Change",
            detail_header="Category (as recorded)",
        )

    def cause_category_changes_csv(self) -> str:
        """One row per change, same rows as the sheet."""
        entries = self._cause_category_changes3904()
        return decision_event_csv(
            entries,
            ["change", "detail", "by", "when"],
            lambda kind: _CHANGE3904.get(kind, kind),
            extra_column=(
                "median_cause_category_changes_per_actor",
                median_cause_category_changes_per_actor_text(entries),
            ),
        )
