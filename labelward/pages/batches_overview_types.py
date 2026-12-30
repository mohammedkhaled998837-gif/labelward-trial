"""Types for the batch overview screens (pages/batches_overview.py)."""

from typing import Protocol

from ..store_admin_types import EventRow
from ..store_batches_labelers import LabelerRow
from ..store_batches_types import BatchRow
from ..store_instructions_types import InstructionSetRow
from ..store_quality_types import QualityReportRow
from ..store_work_manage import (
    AcceptanceDecisionRow3981,
    AdjudicationDecisionRow3994,
)
from .batches_quality import QualityStore

OverviewBatch = BatchRow


LabelerEntry = LabelerRow


InstructionSet = InstructionSetRow


BatchEvent = EventRow


OverviewQuality = QualityReportRow


class OverviewStore(QualityStore, Protocol):
    """The store surface the overview screens use: the quality
    screens' surface plus the labeler/instruction/event reads."""

    def list_labelers(self) -> list[LabelerEntry]: ...

    def list_instruction_sets(self) -> list[InstructionSet]: ...

    def list_events(self, batch_id: int, limit: int) -> list[BatchEvent]: ...

    def count_events(self, batch_id: int) -> int: ...

    def list_acceptance_decision_events(
        self,
    ) -> list[AcceptanceDecisionRow3981]: ...

    def list_adjudication_decision_events(
        self,
    ) -> list[AdjudicationDecisionRow3994]: ...
