"""Rework requests and the quality bar."""

import math
from typing import TYPE_CHECKING

from .store_common import (
    DETECTION_FINAL_MATCH_NOTE,
    StoreError,
    action_decision_events,
    check_no_control_chars,
    check_reason_length,
    entry_date,
    now_iso,
)
from .store_common import recorded_date as _recorded_date_value

if TYPE_CHECKING:
    pass
from .store_work_manage_checks import (
    _check_typed_control_chars,
    _typed_quality_bar_percent,
)
from .store_work_manage_types import (
    QualityBarDecisionRow4035,
    SentBackRow,
    StoreWorkManageContract,
)


class StoreWorkManageReworkMixin(StoreWorkManageContract):
    def request_rework(
        self,
        assignment_id: int,
        reason: str | None,
        requested_by: str | None,
        recorded_date: str | None = None,
    ) -> None:
        sent_date = _recorded_date_value(recorded_date, "send-back recorded date")
        assignment = self.get_assignment(assignment_id)
        if not assignment:
            raise StoreError("assignment not found")
        self._refuse_archived_batch(assignment["batch_id"])
        _check_typed_control_chars(reason, "rework note", allow_newlines=True)
        _check_typed_control_chars(requested_by, "send-back name")
        reason = (reason or "").strip()
        requested_by = (requested_by or "").strip()
        if not reason:
            raise StoreError(
                "Not sent back. The note saying what to fix is blank. Nothing changed."
            )
        check_reason_length(reason, "rework reason")
        if not requested_by:
            raise StoreError("name who sends this work back")
        if assignment["status"] != "submitted" or not assignment["submission"]:
            raise StoreError("only submitted work can be sent back")
        item = self.get_item(assignment["item_id"])
        if not item:
            raise StoreError("task not found; nothing was sent back")
        self._refuse_excluded_work(item, "sent back")
        self._refuse_quiet_final_change(item)
        with self.db:
            self.db.execute(
                "UPDATE assignments SET status = 'rework' WHERE id = ?",
                (assignment_id,),
            )
            self.db.execute(
                "UPDATE submissions SET status = 'rework' WHERE assignment_id = ?",
                (assignment_id,),
            )
            self.db.execute(
                "INSERT INTO rework_requests (assignment_id, reason, "
                "requested_by, created_at, recorded_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    assignment_id,
                    reason,
                    requested_by,
                    now_iso(),
                    sent_date or entry_date(),
                ),
            )
            # The final label, adjudication, and original answers stay on
            # record while rework is open; delivery is blocked instead.
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "rework_requested",
                requested_by,
                f"task {assignment['external_id']} back to "
                f"{assignment['labeler_name']} — {reason}",
            )

    def set_quality_bar(
        self,
        batch_id: int,
        percent: str | float | int | None,
        set_by: str | None,
    ) -> None:
        check_no_control_chars(set_by or "", "who sets the quality bar")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "its quality bar")
        if batch["task_type"] == "detection":
            raise StoreError(
                "a quality bar is a percent match with the final label, "
                "and " + DETECTION_FINAL_MATCH_NOTE + "; no bar is set "
                "for this batch and nothing was saved"
            )
        set_by = (set_by or "").strip()
        if not set_by:
            raise StoreError("name who sets the quality bar")
        bar = _typed_quality_bar_percent(percent)
        if not math.isfinite(bar) or bar < 0 or bar > 100:
            raise StoreError("quality bar must be a percent between 0 and 100")
        with self.db:
            self.db.execute(
                "UPDATE batches SET quality_bar_percent = ?, "
                "quality_bar_set_by = ? WHERE id = ?",
                (bar, set_by, batch_id),
            )
            self._event(
                batch_id,
                None,
                "quality_bar_set",
                set_by,
                f"match-with-final bar {bar:.2f}%",
            )

    def list_quality_bar_decision_events4035(
        self,
    ) -> list[QualityBarDecisionRow4035]:
        """Every recorded quality-bar decision across batches,
        newest first."""
        return action_decision_events(
            self.db,
            {
                "quality_bar_set": "set",
                "quality_bar_cleared": "cleared",
            },
        )

    def send_back_below_bar(
        self,
        batch_id: int,
        reason: str | None,
        requested_by: str | None,
        recorded_date: str | None = None,
    ) -> list[SentBackRow]:
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError("batch not found; nothing was sent back")
        self._refuse_archived_batch(batch_id)
        if batch["task_type"] == "detection":
            raise StoreError(
                "automatic send-back compares each labeler with the "
                "final label, and "
                + DETECTION_FINAL_MATCH_NOTE
                + "; nothing was sent back"
            )
        _check_typed_control_chars(reason, "rework note", allow_newlines=True)
        _check_typed_control_chars(requested_by, "send-back name")
        bar = batch["quality_bar_percent"]
        if bar is None:
            raise StoreError(
                "no quality bar is set for this batch; set one by name "
                "before automatic send-back"
            )
        check_reason_length((reason or "").strip(), "rework reason")
        quality = self.quality(batch_id)
        sent: list[SentBackRow] = []
        for profile in quality["per_labeler"]:
            compared = profile["compared_with_final"]
            if not compared:
                continue
            rate = 100.0 * profile["matched_final"] / compared
            if rate >= bar:
                continue
            for error in profile["errors"]:
                self.request_rework(
                    error["assignment_id"],
                    reason,
                    requested_by,
                    recorded_date=recorded_date,
                )
                sent.append(
                    {
                        "labeler": profile["name"],
                        "external_id": error["external_id"],
                        "rate_percent": rate,
                    }
                )
        return sent

    def recall_rework(
        self,
        assignment_id: int,
        actor: str | None = None,
        recorded_date: str | None = None,
    ) -> bool:
        check_no_control_chars(actor or "", "who recalls this send-back")
        recalled_date = _recorded_date_value(recorded_date, "recall recorded date")
        assignment = self.get_assignment(assignment_id)
        if not assignment:
            raise StoreError("assignment not found")
        if assignment["status"] != "rework":
            return False  # already recalled / not in rework
        self._refuse_archived_batch(assignment["batch_id"])
        with self.db:
            self.db.execute(
                "UPDATE assignments SET status = 'submitted' WHERE id = ?",
                (assignment_id,),
            )
            self.db.execute(
                "UPDATE submissions SET status = 'active' WHERE assignment_id = ?",
                (assignment_id,),
            )
            # A recalled send-back is closed, but it was not reworked:
            # recalled_at keeps the report from claiming a rework
            # answer that was never given.
            self.db.execute(
                "UPDATE rework_requests SET resolved_at = ?, "
                "resolved_recorded_date = ?, recalled_at = ?, "
                "recalled_recorded_date = ? WHERE "
                "assignment_id = ? AND resolved_at IS NULL",
                (
                    now_iso(),
                    recalled_date or entry_date(),
                    now_iso(),
                    recalled_date or entry_date(),
                    assignment_id,
                ),
            )
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "rework_recalled",
                actor,
                f"task {assignment['external_id']} send-back recalled",
            )
        return True
