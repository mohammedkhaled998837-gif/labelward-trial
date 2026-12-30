"""Types for the export modules: the store contract they read.

The protocol names exactly the methods the exporters call, with the
store's own row shapes, so a missing or renamed method — or a shape
that drifted — is a type error here instead of a crash at delivery
time. The real Store satisfies it; that is checked wherever a Store
is passed where an ExportStore is expected.
"""

import sqlite3
from contextlib import AbstractContextManager
from typing import Any, Protocol

from .store_admin_types import (
    AdminItemStateRow,
    FinalCorrectionRow,
    PreviousSnapshotRow,
)
from .store_batches_types import BatchRow, ItemRow
from .store_common import Annotation as StoredAnnotationShape
from .store_delivery_types import (
    DeliveryContentRow,
    DeliveryRow,
    DeliveryVersionRow,
    SignatureEntry,
)
from .store_periods_month_types import MonthRow
from .store_quality_types import QualityReportRow
from .store_training import ErrorPatterns

Row = dict[str, Any]
Annotation = dict[str, Any]
Excluded = list[dict[str, str]]


class ExportStore(Protocol):
    """The store surface the export modules use."""

    db: sqlite3.Connection

    def atomic(self, what: str) -> AbstractContextManager[None]: ...

    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def get_item(self, item_id: int) -> ItemRow | None: ...

    def quality(self, batch_id: int) -> QualityReportRow: ...

    def month(self, start: str | None, end: str | None) -> MonthRow: ...

    def error_patterns(
        self,
        batch_id: int | None = None,
        batch_ids: list[int] | None = None,
    ) -> ErrorPatterns: ...

    def item_state(self, item_id: int) -> AdminItemStateRow: ...

    def list_deliveries(self, batch_id: int) -> list[DeliveryRow]: ...

    def get_delivery(self, delivery_id: int) -> DeliveryContentRow | None: ...

    def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...

    def current_delivery_version(self, batch_id: int) -> DeliveryVersionRow | None: ...

    def delivery_signature(self, batch_id: int) -> list[SignatureEntry]: ...

    def ensure_delivery_version(
        self,
        batch_id: int,
        signature: list[SignatureEntry],
        reason: str | None = None,
        created_by: str | None = None,
        kind: str = "delivery",
        correction_id: int | None = None,
        force_new: bool = False,
        recorded_date_value: str | None = None,
    ) -> DeliveryVersionRow: ...

    def update_delivery_version_snapshot(
        self, version_id: int, extra: dict[str, object]
    ) -> None: ...

    def record_delivery(
        self,
        batch_id: int,
        fmt: str,
        filename: str,
        content: bytes,
        delivered_count: int,
        excluded: Excluded,
        note: str | None = None,
        created_by: str | None = None,
        version: DeliveryVersionRow | None = None,
        recorded_date_value: str | None = None,
    ) -> int: ...

    def _validate_submission_annotations(
        self,
        batch: BatchRow,
        item: ItemRow,
        annotations: list[StoredAnnotationShape],
    ) -> list[StoredAnnotationShape]: ...

    def apply_corrected_final(
        self,
        item_id: int,
        final_annotations: list[StoredAnnotationShape],
        reason: str,
        corrected_by: str,
    ) -> None: ...

    def final_snapshot(self, item_id: int) -> PreviousSnapshotRow: ...

    def record_final_correction(
        self,
        item: ItemRow,
        previous_snapshot: PreviousSnapshotRow,
        previous_version_no: int,
        new_annotations: list[StoredAnnotationShape],
        new_fact: str,
        reason: str,
        corrected_by: str,
        version_no: int,
        diff: dict[str, object],
        affected: dict[str, object],
        recorded_date_value: str | None = None,
    ) -> FinalCorrectionRow: ...

    def get_final_correction(self, correction_id: int) -> FinalCorrectionRow | None: ...

    def withdraw_final_correction(
        self, correction_id: int, reason: str | None, actor: str | None
    ) -> FinalCorrectionRow | None: ...

    def close(self) -> None: ...
