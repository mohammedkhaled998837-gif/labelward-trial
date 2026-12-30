"""Types for the month/period screens (pages/periods.py).

Kept beside the screen so the screen module stays under the size cap;
each shape names only the fields that screen reads, taken from the
store rows that produce them.
"""

from decimal import Decimal
from typing import Protocol

from ..store_periods_issue_types import (
    DeltaLineRow,
    IssuedPeriodRow,
    PeriodViewRow,
    SnapshotTotals,
)
from ..store_periods_month_types import (
    AgreementSummaryRow,
    LabelCountsRow,
    MonthBatchRow,
    MonthCorrectionRow,
    MonthPersonRow,
    MonthRow,
    MonthTotalsRow,
)
from ..store_projects_archive_types import ArchiveRow, TombstoneRow

# The real store rows these screens read, named as the screens name them.
MonthBatch = MonthBatchRow
MonthPerson = MonthPersonRow
MonthTotals = MonthTotalsRow
LabelCounts = LabelCountsRow
Correction = MonthCorrectionRow
PooledAgreement = AgreementSummaryRow
Month = MonthRow
# The real store rows these screens read, named as the screens name them.
PeriodTotals = SnapshotTotals
IssuedPeriod = IssuedPeriodRow
DeltaLine = DeltaLineRow
PeriodView = PeriodViewRow
Archive = ArchiveRow
Tombstone = TombstoneRow


def median_period_finals_per_label(
    per_label_final: dict[str, int],
) -> Decimal | None:
    """Median finals per label over the chosen period's final-label
    counts, each label weighted equally including a real zero: the
    middle final count, or the mean of the two middle counts for
    an even label count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). With no label counts
    the median is undefined, never 0. No typical finals-per-label
    count is invented."""
    counts = sorted(per_label_final.values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Decimal(counts[middle])
    return Decimal(counts[middle - 1] + counts[middle]) / 2


def median_period_finals_text(per_label_final: dict[str, int]) -> str:
    median = median_period_finals_per_label(per_label_final)
    return "undefined" if median is None else f"{median:.2f}"


class PeriodsStore(Protocol):
    """The store surface the month/period screens use."""

    def month(self, start: str | None, end: str | None) -> Month: ...

    def fiscal_start_month(self) -> int | None: ...

    def period_view(self, level: str, period: str) -> PeriodView: ...

    def list_issued_periods(self) -> list[IssuedPeriod]: ...

    def get_issued_period(self, report_id: int) -> IssuedPeriod | None: ...

    def list_archives(self) -> list[Archive]: ...

    def list_tombstones(self) -> list[Tombstone]: ...
