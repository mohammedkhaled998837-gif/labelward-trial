"""Shared contract for the store quality computation mixins."""

import sqlite3
from collections.abc import Sequence
from typing import TYPE_CHECKING, TypedDict

from .store_batches_types import BatchRow, ItemRow
from .store_contract import StoreContract
from .store_delivery_types import DeliveryVersionRow
from .store_instructions_types import BatchInstructionsRow
from .store_quality_agreement import (
    AcceptedSingleRow,
    AdjudicationRow,
    AssignmentRow,
    FinalRow,
    ItemStateRow,
    StoreQualityAgreementMixin,
    SubmissionRow,
)
from .store_wages import WageStatementRow
from .store_work_submit import SubmissionRow as _StoredSubmissionRow


class _DeliveryVersionRef(TypedDict):
    """The current delivery version fields quality reads."""

    version_no: int


class StoreQualityBaseMixin(StoreQualityAgreementMixin, StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def get_wage_statement(self, statement_id: int) -> WageStatementRow | None: ...

        def batch_instructions(
            self, batch: BatchRow
        ) -> BatchInstructionsRow | None: ...

        def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...

        def current_delivery_version(
            self, batch_id: int
        ) -> _DeliveryVersionRef | None: ...

        @staticmethod
        def _submission_dict(row: sqlite3.Row) -> _StoredSubmissionRow: ...

        def _final_label(
            self,
            submissions: Sequence[SubmissionRow],
            open_assignments: Sequence[AssignmentRow],
            adjudication: AdjudicationRow | None,
            accepted: AcceptedSingleRow | None,
            task_type: str = "classification",
        ) -> tuple[FinalRow | None, str | None]: ...

        # Provided by StoreQualityReportMixin in the Store MRO; the
        # other quality families read the whole-batch report and its
        # item states through these two.
        def _item_states(
            self, batch: BatchRow, items: Sequence[ItemRow]
        ) -> list[ItemStateRow]: ...
