"""Types for the assignment/delivery screens (pages/batches_assignment.py).

Kept beside the screen so the screen module stays under the size cap;
each shape names only the fields that screen reads, taken from the
store rows that produce them.
"""

from typing import Protocol, TypedDict

from ..store_admin_types import EventRow
from ..store_batches_types import BatchRow
from ..store_delivery_types import DeliveryRow, DeliveryVersionRow
from ..store_quality_types import QualityReportRow
from ..store_work_submit import AssignmentRow


class Delivery(TypedDict):
    """One delivery row (store.list_deliveries), fields this screen reads."""

    id: int
    format: str
    filename: str
    sha256: str
    delivered_count: int
    excluded_count: int
    created_at: str
    supersedes_id: int | None
    version_no: int | None


class DeliveryVersion(TypedDict):
    """One delivery version row (store.list_delivery_versions)."""

    version_no: int
    kind: str
    status: str
    reason: str | None
    created_by: str | None
    created_at: str


# The real store rows this screen reads, named as the screen names them.
Assignment = AssignmentRow
Event = EventRow


class AssignmentStore(Protocol):
    """The store surface the assignment/delivery screens use,
    including the quality report exporters.delivery_plan reads."""

    def get_assignment(self, assignment_id: int) -> Assignment | None: ...

    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def quality(self, batch_id: int) -> QualityReportRow: ...

    def list_deliveries(self, batch_id: int) -> list[DeliveryRow]: ...

    def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...

    def list_events(self, batch_id: int, limit: int = 100) -> list[Event]: ...

    def count_events(self, batch_id: int) -> int: ...
