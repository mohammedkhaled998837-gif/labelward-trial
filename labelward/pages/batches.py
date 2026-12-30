"""Screen page methods split from web.py; behavior unchanged."""

from typing import TYPE_CHECKING

from ..store import Store
from .batches_assignment import BatchesAssignmentPagesMixin
from .batches_import import BatchesImportPagesMixin
from .batches_item import BatchesItemPagesMixin
from .batches_overview import BatchesOverviewPagesMixin
from .capacity import CapacityPagesMixin
from .gold import GoldPagesMixin
from .revisions import RevisionsPagesMixin
from .split import SplitPagesMixin


class BatchesPagesMixin(
    BatchesImportPagesMixin,
    BatchesOverviewPagesMixin,
    BatchesItemPagesMixin,
    BatchesAssignmentPagesMixin,
    GoldPagesMixin,
    CapacityPagesMixin,
    SplitPagesMixin,
    RevisionsPagesMixin,
):
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # every batch screen's narrower surface.
        @property
        def store(self) -> Store: ...
