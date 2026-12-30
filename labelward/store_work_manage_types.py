"""Row shapes and the store contract for work management."""

from typing import TYPE_CHECKING, TypedDict

from .store_common import (
    ActionDecisionRow,
    BatchKindDecisionRow,
    KindDecisionRow,
)
from .store_contract import StoreContract
from .store_work_accept import _ItemRef as _ItemRef

if TYPE_CHECKING:
    from .store_work_submit import AssignmentRow


AcceptanceDecisionRow3981 = KindDecisionRow


ExclusionDecisionRow4008 = KindDecisionRow


AdjudicationDecisionRow3994 = KindDecisionRow


SendBackDecisionRow4000 = KindDecisionRow


BatchIdentityDecisionRow4040 = BatchKindDecisionRow


ReassignmentDecisionRow4020 = KindDecisionRow


QualityBarDecisionRow4035 = ActionDecisionRow


class SentBackRow(TypedDict):
    """One wrong task sent back by send_back_below_bar."""

    labeler: str
    external_id: str
    rate_percent: float


class StoreWorkManageContract(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def get_assignment(self, assignment_id: int) -> AssignmentRow | None: ...

        def _refuse_excluded_work(self, item: _ItemRef, action: str) -> None: ...

        def _refuse_quiet_final_change(self, item: _ItemRef) -> None: ...
