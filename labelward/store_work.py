"""Labeling work for the store: composition of the work mixins."""

from .store_work_adjudicate import (
    StoreWorkAdjudicateMixin,
)
from .store_work_manage import StoreWorkManageMixin
from .store_work_submit import StoreWorkSubmitMixin


class StoreWorkMixin(
    StoreWorkSubmitMixin, StoreWorkAdjudicateMixin, StoreWorkManageMixin
):
    """All StoreWorkMixin methods, composed by domain."""
