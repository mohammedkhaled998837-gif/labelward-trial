"""Types for the item/adjudication screens (pages/batches_item.py).

Kept beside the screen so the screen module stays under the size cap;
each shape names only the fields that screen reads, taken from the
store rows that produce them.
"""

from typing import Protocol, TypedDict

from ..store_admin_types import AdminItemStateRow, EventRow, FinalCorrectionRow
from ..store_batches_labelers import LabelerRow
from ..store_batches_types import BatchRow, ItemRow
from ..store_common import Annotation
from ..store_delivery_types import DeliveryRow
from ..store_quality_agreement import FinalRow

# The real store rows this screen reads, named as the screen names them.
Item = ItemRow
Batch = BatchRow
ItemState = AdminItemStateRow
Labeler = LabelerRow
FinalCorrection = FinalCorrectionRow
Delivery = DeliveryRow
Event = EventRow


class AffectedMonth(TypedDict):
    """The month a correction touches, by its start and end dates."""

    start: str
    end: str


class CorrectionPreview(TypedDict):
    """exporters.preview_final_correction, as the preview screen reads it."""

    item: ItemRow
    batch: BatchRow
    previous_final: FinalRow | None
    new_annotations: list[Annotation]
    diff: dict[str, object]
    version_no: int
    previous_version_no: int
    affected_batches: list[str]
    affected_month: AffectedMonth
    new_fact: str
    reason: str
    corrected_by: str
    diff_lines: list[str]


class ItemStore(Protocol):
    """The store surface the item/adjudication screens use."""

    def item_state(self, item_id: int) -> ItemState: ...

    def get_batch(self, batch_id: int) -> Batch | None: ...

    def list_labelers(self) -> list[Labeler]: ...

    def adjudication_token(self, item_id: int) -> str: ...

    def list_final_corrections(self, batch_id: int) -> list[FinalCorrection]: ...

    def list_deliveries(self, batch_id: int) -> list[Delivery]: ...

    def list_events(self, batch_id: int, limit: int = 100) -> list[Event]: ...

    def count_events(self, batch_id: int) -> int: ...
