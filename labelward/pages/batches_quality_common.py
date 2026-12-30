"""Shared contract and print scaffolding for batch quality screens."""

from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from ..balance import BalanceReport
from ..box_agreement import BoxAgreementReport
from ..confusion import ConfusionReport
from ..cost_per_task import CostPerTaskReport
from ..drift import DriftReport
from ..duplicates import DuplicateReport
from ..error_trend import ErrorTrendReport
from ..iou_review import IouReviewSummary
from ..pair_matrix import PairMatrixReport
from ..store_batches_types import BatchRow
from ..store_quality_agreement import AgreementRow, LabelerProfileRow, PairwiseRow
from ..store_quality_types import QualityReportRow
from ..store_wages import WageStatementRow
from ..throughput import ThroughputReport
from ..time_outliers import TimeOutliersReport
from ..triage import TriageReport
from ..uncertainty import UncertaintyReport
from .common import PagesShellContract

PairwiseAgreement = PairwiseRow
Agreement = AgreementRow
LabelerProfile = LabelerProfileRow
Quality = QualityReportRow
Batch = BatchRow


class QualityStore(Protocol):
    """The store surface the agreement/quality screens use."""

    def get_batch(self, batch_id: int) -> Batch | None: ...

    def quality(self, batch_id: int) -> Quality: ...

    def box_agreement(self, batch_id: int, threshold: float) -> BoxAgreementReport: ...

    def iou_review(self, batch_id: int, threshold: float) -> IouReviewSummary: ...

    def disagreement_triage(
        self, batch_id: int, criterion: str | None = None
    ) -> TriageReport: ...

    def duplicate_tasks(
        self, batch_id: int, threshold: float | str
    ) -> DuplicateReport: ...

    def label_balance(
        self, batch_id: int, targets_text: str | None = None
    ) -> BalanceReport: ...

    def confusion_matrices(self, batch_id: int) -> ConfusionReport: ...

    def pair_matrix(self, batch_id: int) -> PairMatrixReport: ...

    def cost_per_task(
        self, batch_id: int, statement_ids: list[int]
    ) -> CostPerTaskReport: ...

    def list_wage_statements(self) -> list[WageStatementRow]: ...

    def labeler_throughput(self, batch_id: int) -> ThroughputReport: ...

    def time_outliers(
        self, batch_id: int, factor_text: str | None = None
    ) -> TimeOutliersReport: ...

    def list_batches(self) -> list[Batch]: ...

    def label_drift(
        self, batch_id: int, other_text: str | None = None
    ) -> DriftReport: ...
    def error_cause_trend(self, batch_id: int) -> ErrorTrendReport: ...

    def uncertainty_queue(
        self, batch_id: int, threshold_text: str | None = None
    ) -> UncertaintyReport: ...


def _batches_quality_rate_text(value: Decimal | float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


class BatchesQualityBaseMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> QualityStore: ...
