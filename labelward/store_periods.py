"""Period reporting for the store: composition of the period mixins."""

from .store_periods_issue import StorePeriodsIssueMixin
from .store_periods_month import StorePeriodsMonthMixin
from .store_periods_snapshot import StorePeriodsSnapshotMixin
from .store_periods_split import StorePeriodsSplitMixin


class StorePeriodsMixin(
    StorePeriodsMonthMixin,
    StorePeriodsSplitMixin,
    StorePeriodsSnapshotMixin,
    StorePeriodsIssueMixin,
):
    """All StorePeriodsMixin methods, composed by domain."""
