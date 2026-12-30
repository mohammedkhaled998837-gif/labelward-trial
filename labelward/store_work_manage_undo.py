"""Undoing adjudications and accepts; decision-event listings."""

import json
from typing import TYPE_CHECKING

from .store_common import (
    StoreError,
    annotations_text,
    atomic_press,
    check_no_control_chars,
    kind_decision_events,
)

if TYPE_CHECKING:
    pass
from .store_work_manage_types import (
    AcceptanceDecisionRow3981,
    AdjudicationDecisionRow3994,
    ExclusionDecisionRow4008,
    ReassignmentDecisionRow4020,
    SendBackDecisionRow4000,
    StoreWorkManageContract,
)


class StoreWorkManageUndoMixin(StoreWorkManageContract):
    @atomic_press("undoing the adjudication")
    def undo_adjudication(self, item_id: int, actor: str | None = None) -> bool:
        check_no_control_chars(actor or "", "who undoes this adjudication")
        item = self.get_item(item_id)
        if not item:
            raise StoreError("task not found")
        row = self.db.execute(
            "SELECT * FROM adjudications WHERE item_id = ?", (item_id,)
        ).fetchone()
        if not row:
            return False  # already undone; recognised, not applied twice
        self._refuse_archived_batch(item["batch_id"])
        self._refuse_quiet_final_change(item)
        with self.atomic("undoing the final decision"):
            self.db.execute("DELETE FROM adjudications WHERE item_id = ?", (item_id,))
            was = (
                repr(row["final_label"])
                if row["final_label"] is not None
                else annotations_text(json.loads(row["final_annotations_json"]))
            )
            self._event(
                item["batch_id"],
                item_id,
                "adjudication_undone",
                actor,
                f"task {item['external_id']}: was "
                f"{was} by {row['adjudicator']} "
                f"— {row['reason']}",
            )
        return True

    @atomic_press("undoing the acceptance")
    def undo_accept_single(self, item_id: int, actor: str | None = None) -> bool:
        check_no_control_chars(actor or "", "who undoes this acceptance")
        item = self.get_item(item_id)
        if not item:
            raise StoreError("task not found")
        exists = self.db.execute(
            "SELECT 1 FROM accepted_singles WHERE item_id = ?",
            (item_id,),
        ).fetchone()
        if exists:
            self._refuse_archived_batch(item["batch_id"])
            self._refuse_quiet_final_change(item)
        with self.atomic("undoing the final decision"):
            cur = self.db.execute(
                "DELETE FROM accepted_singles WHERE item_id = ?", (item_id,)
            )
            if cur.rowcount == 0:
                return False
            self._event(
                item["batch_id"],
                item_id,
                "accept_single_undone",
                actor,
                f"task {item['external_id']}",
            )
        return True

    def list_acceptance_decision_events(
        self,
    ) -> list[AcceptanceDecisionRow3981]:
        """Every recorded acceptance decision, newest first."""
        return kind_decision_events(
            self.db, ["accepted_single", "accept_single_undone"]
        )

    def list_exclusion_decision_events4008(
        self,
    ) -> list[ExclusionDecisionRow4008]:
        """Every recorded exclusion decision, newest first."""
        return kind_decision_events(self.db, ["task_excluded", "task_unexcluded"])

    def list_adjudication_decision_events(
        self,
    ) -> list[AdjudicationDecisionRow3994]:
        """Every recorded adjudication decision, newest first."""
        return kind_decision_events(self.db, ["adjudicated", "adjudication_undone"])

    def list_send_back_decision_events4000(
        self,
    ) -> list[SendBackDecisionRow4000]:
        """Every recorded send-back decision, newest first."""
        return kind_decision_events(self.db, ["rework_requested", "rework_recalled"])

    def list_reassignment_decision_events4020(
        self,
    ) -> list[ReassignmentDecisionRow4020]:
        """Every recorded reassignment decision, newest first."""
        return kind_decision_events(
            self.db, ["assignment_reassigned", "assignment_removed"]
        )
