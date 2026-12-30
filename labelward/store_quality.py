"""Store quality computation, composed from its family mixins.

The computation lives beside this module by family (whole-batch
report, queues, agreement measures, operations) over the shared
contract in store_quality_base; this module composes them under the
original name so importers are unchanged.
"""

import sqlite3

from .store_instructions_types import InstructionVersionRow, parse_label_set
from .store_quality_base import _DeliveryVersionRef
from .store_quality_measures import StoreQualityMeasuresMixin
from .store_quality_operations import StoreQualityOperationsMixin
from .store_quality_queues import StoreQualityQueuesMixin
from .store_quality_report import StoreQualityReportMixin
from .store_quality_types import opt_str

__all__ = ["StoreQualityMixin", "_DeliveryVersionRef"]


class StoreQualityMixin(
    StoreQualityReportMixin,
    StoreQualityQueuesMixin,
    StoreQualityMeasuresMixin,
    StoreQualityOperationsMixin,
):
    # ------------------------------------------- instructions (item 4a)
    # Owner: the QA lead writes the instruction text and decides when
    # a version comes into force. A version is never edited after
    # creation and never retro-applied: batches and assignments cite
    # the version in force when they were attached/assigned, and the
    # report keeps citing it after newer versions activate.

    @staticmethod
    def _instruction_version_dict(row: sqlite3.Row) -> InstructionVersionRow:
        return {
            "id": int(row["id"]),
            "instruction_set_id": int(row["instruction_set_id"]),
            "version_no": int(row["version_no"]),
            "text": str(row["text"]),
            "reason": opt_str(row["reason"]),
            "status": str(row["status"]),
            "created_by": str(row["created_by"]),
            "created_at": str(row["created_at"]),
            "activated_by": opt_str(row["activated_by"]),
            "activated_at": opt_str(row["activated_at"]),
            "withdrawn_by": opt_str(row["withdrawn_by"]),
            "withdrawn_at": opt_str(row["withdrawn_at"]),
            "withdraw_reason": opt_str(row["withdraw_reason"]),
            "activated_date": opt_str(row["activated_date"]),
            "set_name": str(row["set_name"]),
            "label_set": parse_label_set(str(row["label_set_json"])),
            "label": f"{row['set_name']} version {row['version_no']}",
        }
