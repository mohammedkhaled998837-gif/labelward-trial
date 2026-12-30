"""The shared contract every store mixin is written against.

Store is composed of sibling mixins (see store.py); each mixin
calls methods and attributes the others provide. The declarations
every mixin shares -- the database handle, the lock, and the
sibling methods more than one mixin relies on -- live here once,
so each mixin's own contract is checked instead of assumed
without repeating the declarations in every module. A mixin that
needs a sibling method only it calls still declares that one
itself.
"""

import sqlite3
import threading
from collections.abc import Sequence
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .store_admin_types import AdminItemStateRow, FinalCorrectionRow
    from .store_batches_labelers import LabelerRow
    from .store_batches_types import BatchRow, ItemRow
    from .store_delivery_types import DeliveryRow
    from .store_periods_issue_types import IssuedPeriodRow
    from .store_projects_types import ProjectRow
    from .store_quality_types import QualityReportRow


class StoreContract:
    # Set by Store.__init__ in store.py.
    db: sqlite3.Connection
    _lock: threading.RLock

    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def atomic(self, what: str) -> AbstractContextManager[None]: ...

        def _event(
            self,
            batch_id: int | None,
            item_id: int | None,
            kind: str,
            actor: str | None,
            detail: str,
        ) -> None: ...

        def _project_history(
            self,
            project_id: int | None,
            batch_id: int | None,
            action: str,
            old: str | None,
            new: str | None,
            reason: str | None,
            actor: str | None,
        ) -> None: ...

        def _insert_assignment(
            self,
            batch_id: int,
            item_id: int,
            labeler_id: int,
            kind: str,
            status: str,
            instruction_version_id: int | None = None,
        ) -> int | None: ...

        def _refuse_archived_batch(self, batch_id: int) -> None: ...

        def _refuse_delivered_batch(self, batch_id: int, what: str) -> None: ...

        def _refuse_gold_item(self, item_id: int, what: str) -> None: ...

        def _refuse_labeler_delivered(
            self, labeler_ids: Sequence[int], what: str
        ) -> None: ...

        def _has_deliveries(self, batch_id: int) -> bool: ...

        def get_batch(self, batch_id: int) -> BatchRow | None: ...

        def list_batches(self) -> list[BatchRow]: ...

        def get_item(self, item_id: int) -> ItemRow | None: ...

        def list_items(self, batch_id: int) -> list[ItemRow]: ...

        def item_state(self, item_id: int) -> AdminItemStateRow: ...

        def get_labeler(self, labeler_id: int) -> LabelerRow | None: ...

        def list_labelers(self) -> list[LabelerRow]: ...

        def get_project(self, project_id: int | None) -> ProjectRow | None: ...

        def quality(self, batch_id: int) -> QualityReportRow: ...

        def list_deliveries(self, batch_id: int) -> list[DeliveryRow]: ...

        def list_final_corrections(self, batch_id: int) -> list[FinalCorrectionRow]: ...

        def fiscal_start_month(self) -> int | None: ...

        def _period_bounds(
            self, level: str, period: str | None
        ) -> tuple[str, str, list[tuple[str, str]]]: ...

        def list_issued_periods(self) -> list[IssuedPeriodRow]: ...
