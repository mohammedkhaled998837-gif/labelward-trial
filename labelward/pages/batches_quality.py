"""Batch agreement, disagreements, and quality screens.

The screens live in family mixins beside this module (agreement,
matrices, queues, balance/cost, drift/duplicates, throughput,
summary, detection) over the shared contract and print scaffolding
in batches_quality_common; this module composes them under the
original name so importers are unchanged.
"""

from .batches_quality_agreement import BatchesQualityAgreementPagesMixin
from .batches_quality_balance_cost import BatchesQualityBalanceCostPagesMixin
from .batches_quality_common import (
    Agreement,
    Batch,
    LabelerProfile,
    PairwiseAgreement,
    Quality,
    QualityStore,
)
from .batches_quality_detection import BatchesQualityDetectionPagesMixin
from .batches_quality_drift_duplicates import (
    BatchesQualityDriftDuplicatesPagesMixin,
)
from .batches_quality_matrices import BatchesQualityMatricesPagesMixin
from .batches_quality_queues import BatchesQualityQueuesPagesMixin
from .batches_quality_summary import BatchesQualitySummaryPagesMixin
from .batches_quality_throughput import BatchesQualityThroughputPagesMixin

__all__ = [
    "Agreement",
    "Batch",
    "BatchesQualityPagesMixin",
    "LabelerProfile",
    "PairwiseAgreement",
    "Quality",
    "QualityStore",
]


class BatchesQualityPagesMixin(
    BatchesQualityAgreementPagesMixin,
    BatchesQualityMatricesPagesMixin,
    BatchesQualityQueuesPagesMixin,
    BatchesQualityBalanceCostPagesMixin,
    BatchesQualityDriftDuplicatesPagesMixin,
    BatchesQualityThroughputPagesMixin,
    BatchesQualitySummaryPagesMixin,
    BatchesQualityDetectionPagesMixin,
):
    """Every batch quality screen, composed from its family mixins."""
