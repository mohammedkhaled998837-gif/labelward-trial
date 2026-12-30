"""Domain methods split from store.py; behavior unchanged."""

import json
import unicodedata
from typing import TYPE_CHECKING

from .store_admin_labelers import StoreAdminLabelersMixin
from .store_admin_labels import StoreAdminLabelsMixin
from .store_admin_state import StoreAdminStateMixin
from .store_admin_types import (
    AllEventRow4064,
    EventRow,
    FinalCorrectionRow,
    ReworkNoteDecisionRow4038,
    WithdrawnLabelDecisionRow4014,
    event_row,
)
from .store_batches_types import ItemRow
from .store_common import (
    StoreError,
    atomic_press,
    batch_decision_events,
    check_name_length,
    check_no_control_chars,
    check_reason_length,
    check_text_length,
    now_iso,
)
from .store_contract import StoreContract
from .store_instructions_types import InstructionVersionRow
from .store_work_manage import _check_typed_control_chars
from .store_work_submit import AssignmentRow as _AssignmentRow


def _check_long_text_control_chars(value: str, what: str) -> None:
    """Refuse a typed long text carrying a control character, by name.

    Read the value as typed, before stripping: whitespace-like control
    characters (VT, FF, NEL) would otherwise vanish silently and the
    clean spelling be stored, and an internal one would be stored
    invisibly. Tab and newlines are allowed in a long text.
    """
    for char in value:
        if char not in "\t\r\n" and unicodedata.category(char) == "Cc":
            raise StoreError(
                f"{what} contains control character U+{ord(char):04X}; "
                "remove it and save again; nothing was saved"
            )


class StoreAdminMixin(
    StoreAdminLabelsMixin, StoreAdminLabelersMixin, StoreAdminStateMixin, StoreContract
):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def get_assignment(self, assignment_id: int) -> _AssignmentRow | None: ...

        def get_final_correction(
            self, correction_id: int
        ) -> FinalCorrectionRow | None: ...

        def _get_instruction_version(
            self, version_id: int
        ) -> InstructionVersionRow | None: ...

        def _refuse_excluded_work(self, item: ItemRow, action: str) -> None: ...

        def _refuse_quiet_final_change(self, item: ItemRow) -> None: ...

        def _delivered_in_current_version(self, item: ItemRow) -> bool: ...

    @atomic_press("withdrawing the final correction")
    def withdraw_final_correction(
        self, correction_id: int, reason: str | None, actor: str | None
    ) -> FinalCorrectionRow | None:
        check_no_control_chars(
            reason or "", "correction withdraw reason", allow_newlines=True
        )
        check_no_control_chars(actor or "", "who withdraws this correction")
        reason = (reason or "").strip()
        actor = (actor or "").strip()
        if not reason:
            raise StoreError("write why this correction is withdrawn; nothing changed")
        if not actor:
            raise StoreError("name who withdraws this correction")
        check_text_length(reason, "correction withdraw reason")
        check_name_length(actor, "who withdraws this correction")
        correction = self.get_final_correction(correction_id)
        if not correction:
            raise StoreError("correction not found")
        self._refuse_archived_batch(correction["batch_id"])
        if correction["status"] != "current":
            later = self.db.execute(
                "SELECT id FROM final_corrections WHERE item_id = ? "
                "AND id > ? AND status = 'current' ORDER BY id",
                (correction["item_id"], correction_id),
            ).fetchone()
            if later:
                raise StoreError(
                    f"correction #{correction_id} cannot be withdrawn "
                    f"out of order: later correction #{later['id']} "
                    "supersedes it and is current. Withdraw "
                    f"#{later['id']} first; nothing changed"
                )
            raise StoreError(
                f"correction #{correction_id} is already "
                f"{correction['status']}; nothing changed"
            )
        self.get_item(correction["item_id"])
        snapshot = correction["previous_snapshot"]
        with self.atomic("withdrawing the final correction"):
            self.db.execute(
                "DELETE FROM adjudications WHERE item_id = ?",
                (correction["item_id"],),
            )
            self.db.execute(
                "DELETE FROM accepted_singles WHERE item_id = ?",
                (correction["item_id"],),
            )
            adjudication = snapshot.get("adjudication")
            if adjudication:
                self.db.execute(
                    "INSERT INTO adjudications (item_id, final_label, "
                    "final_annotations_json, reason, adjudicator, "
                    "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        correction["item_id"],
                        adjudication["final_label"],
                        json.dumps(
                            adjudication["final_annotations"], ensure_ascii=False
                        ),
                        adjudication["reason"],
                        adjudication["adjudicator"],
                        adjudication["created_at"],
                        adjudication["updated_at"],
                    ),
                )
            accepted = snapshot.get("accepted_single")
            if accepted:
                self.db.execute(
                    "INSERT INTO accepted_singles (item_id, accepted_by, "
                    "reason, created_at) VALUES (?, ?, ?, ?)",
                    (
                        correction["item_id"],
                        accepted["accepted_by"],
                        accepted["reason"],
                        accepted["created_at"],
                    ),
                )
            self.db.execute(
                "UPDATE final_corrections SET status = 'withdrawn', "
                "withdrawn_by = ?, withdrawn_at = ?, withdraw_reason = ? "
                "WHERE id = ?",
                (actor, now_iso(), reason, correction_id),
            )
            # Prior version current again; corrected version stays,
            # marked withdrawn. Its files are not deleted or edited.
            self.db.execute(
                "UPDATE delivery_versions SET status = 'withdrawn' "
                "WHERE batch_id = ? AND version_no = ?",
                (correction["batch_id"], correction["version_no"]),
            )
            self.db.execute(
                "UPDATE delivery_versions SET status = 'current' "
                "WHERE batch_id = ? AND version_no = ?",
                (correction["batch_id"], correction["previous_version_no"]),
            )
            # The correction that produced the restored version is
            # current again (strict reverse-order withdrawal).
            self.db.execute(
                "UPDATE final_corrections SET status = 'current' "
                "WHERE batch_id = ? AND version_no = ? "
                "AND status = 'superseded'",
                (correction["batch_id"], correction["previous_version_no"]),
            )
            self._event(
                correction["batch_id"],
                correction["item_id"],
                "final_correction_withdrawn",
                actor,
                f"task {correction['external_id']}: correction to "
                f"version {correction['version_no']} withdrawn, "
                f"version {correction['previous_version_no']} current "
                f"again — {reason}",
            )
        return self.get_final_correction(correction_id)

    def count_events(self, batch_id: int) -> int:
        row = self.db.execute(
            "SELECT COUNT(*) FROM events WHERE batch_id = ?", (batch_id,)
        ).fetchone()
        return int(row[0]) if row else 0

    def list_events(self, batch_id: int, limit: int = 100) -> list[EventRow]:
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE batch_id = ? ORDER BY id DESC LIMIT ?",
                (batch_id, limit),
            )
        ]

    def list_all_event_rows4064(self) -> list[AllEventRow4064]:
        """Every recorded event across batches, newest first."""
        return [
            {
                "batch_name": r["batch_name"],
                "task_id": r["task_id"],
                "kind": str(r["kind"]),
                "detail": str(r["detail"] or ""),
                "actor": str(r["actor"] or ""),
                "created_at": str(r["created_at"]),
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, "
                "i.external_id AS task_id, e.kind, e.detail, "
                "e.actor, e.created_at FROM events e "
                "LEFT JOIN batches b ON b.id = e.batch_id "
                "LEFT JOIN items i ON i.id = e.item_id "
                "ORDER BY e.id DESC"
            )
        ]

    def list_withdrawn_label_decision_events4014(
        self,
    ) -> list[WithdrawnLabelDecisionRow4014]:
        """Every recorded label withdrawal, newest first."""
        return batch_decision_events(self.db, ["label_withdrawn"])

    # ---------------------------------------------- withdraw / reassign

    @atomic_press("withdrawing the label")
    def withdraw_label(self, assignment_id: int, actor: str | None = None) -> bool:
        check_no_control_chars(actor or "", "who withdraws this label")
        assignment = self.get_assignment(assignment_id)
        if not assignment or not assignment["submission"]:
            return False
        if assignment["submission"]["status"] == "withdrawn":
            return False
        item = self.get_item(assignment["item_id"])
        if item is None:
            raise StoreError("task not found; nothing was changed")
        self._refuse_archived_batch(item["batch_id"])
        self._refuse_quiet_final_change(item)
        with self.atomic("withdrawing the label"):
            self.db.execute(
                "UPDATE submissions SET status = 'withdrawn' WHERE id = ?",
                (assignment["submission"]["id"],),
            )
            new_status = "rework" if assignment["status"] == "rework" else "pending"
            self.db.execute(
                "UPDATE assignments SET status = ? WHERE id = ?",
                (new_status, assignment_id),
            )
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "label_withdrawn",
                actor,
                f"task {assignment['external_id']} withdrawn by "
                f"{assignment['labeler_name']}; answer kept in history",
            )
        return True

    @atomic_press("reassigning the assignment")
    def reassign_assignment(
        self, assignment_id: int, new_labeler_id: int, actor: str | None = None
    ) -> None:
        check_no_control_chars(actor or "", "who reassigns this work")
        assignment = self.get_assignment(assignment_id)
        if not assignment:
            raise StoreError("assignment not found")
        if assignment["status"] not in ("pending", "cancelled"):
            raise StoreError(
                "only a pending assignment can be reassigned; submitted "
                "work is corrected by resubmission, withdrawal, or rework"
            )
        item = self.get_item(assignment["item_id"])
        if item is None:
            raise StoreError("task not found; nothing was reassigned")
        self._refuse_excluded_work(item, "reassigned")
        self._refuse_quiet_final_change(item)
        new_labeler = self.get_labeler(new_labeler_id)
        if not new_labeler:
            raise StoreError("new labeler not found")
        if new_labeler.get("status") == "left":
            raise StoreError(
                f"{new_labeler['name']} left the team "
                f"({new_labeler.get('left_date') or new_labeler['left_at']}: "
                f"{new_labeler['left_reason']}) "
                "and gets no new assignments; nothing was reassigned"
            )
        clash = self.db.execute(
            "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
            (assignment["item_id"], new_labeler_id),
        ).fetchone()
        if clash:
            raise StoreError(f"{new_labeler['name']} already has this task")
        # Work reassigned now is done under the version in force
        # now, not the version the first labeler was assigned under.
        version_id = assignment.get("instruction_version_id")
        batch = self.get_batch(assignment["batch_id"])
        batch_version_id = batch["instruction_version_id"] if batch else None
        if batch_version_id:
            current = self._get_instruction_version(batch_version_id)
            if current:
                in_force = self.db.execute(
                    "SELECT id FROM instruction_versions WHERE "
                    "instruction_set_id = ? AND status = 'in-force'",
                    (current["instruction_set_id"],),
                ).fetchone()
                if in_force:
                    version_id = in_force["id"]
        with self.atomic("reassigning the assignment"):
            self.db.execute(
                "UPDATE assignments SET labeler_id = ?, "
                "status = 'pending', instruction_version_id = ? "
                "WHERE id = ?",
                (new_labeler_id, version_id, assignment_id),
            )
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "assignment_reassigned",
                actor,
                f"task {assignment['external_id']}: "
                f"{assignment['labeler_name']} -> {new_labeler['name']}",
            )

    def edit_rework_note(
        self, assignment_id: int, note: str | None, actor: str | None = None
    ) -> None:
        check_no_control_chars(actor or "", "who edits the rework note")
        _check_typed_control_chars(note, "rework note", allow_newlines=True)
        note = (note or "").strip()
        if not note:
            raise StoreError("the rework note cannot be blank")
        check_reason_length(note, "rework note")
        assignment = self.get_assignment(assignment_id)
        if not assignment or not assignment["open_rework"]:
            raise StoreError("no open rework on this assignment")
        self._refuse_archived_batch(assignment["batch_id"])
        old = assignment["open_rework"]["reason"]
        with self.db:
            self.db.execute(
                "UPDATE rework_requests SET reason = ? WHERE id = ?",
                (note, assignment["open_rework"]["id"]),
            )
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "rework_note_edited",
                actor,
                f"task {assignment['external_id']}: {old!r} -> {note!r}",
            )

    def list_rework_note_decision_events4038(
        self,
    ) -> list[ReworkNoteDecisionRow4038]:
        """Every recorded rework note edit across batches, newest
        first."""
        return batch_decision_events(self.db, ["rework_note_edited"])

    # --------------------------------------------------------- exclusions

    @atomic_press("excluding the task")
    def exclude_item(
        self, item_id: int, reason: str | None, excluded_by: str | None
    ) -> None:
        item = self.get_item(item_id)
        if not item:
            raise StoreError("task not found")
        self._refuse_archived_batch(item["batch_id"])
        self._refuse_gold_item(item_id, "exclude")
        _check_long_text_control_chars(reason or "", "exclusion reason")
        check_no_control_chars(excluded_by or "", "who excludes this task")
        reason = (reason or "").strip()
        excluded_by = (excluded_by or "").strip()
        if not reason or not excluded_by:
            raise StoreError("name who excludes this task and why")
        if self._delivered_in_current_version(item):
            raise StoreError(
                "this batch has been delivered, so a delivered task "
                "cannot be excluded quietly here — the frozen "
                "delivery carries it; use Correct delivered final "
                "on the task page, with a new fact and a written "
                "reason, beside the frozen old delivery"
            )
        with self.atomic("excluding the task"):
            self.db.execute(
                "INSERT OR REPLACE INTO exclusions (item_id, reason, "
                "excluded_by, created_at) VALUES (?, ?, ?, ?)",
                (item_id, reason, excluded_by, now_iso()),
            )
            self._event(
                item["batch_id"],
                item_id,
                "task_excluded",
                excluded_by,
                f"task {item['external_id']} — {reason}",
            )

    @atomic_press("undoing the exclusion")
    def unexclude_item(self, item_id: int, actor: str | None = None) -> bool:
        check_no_control_chars(actor or "", "who un-excludes this task")
        item = self.get_item(item_id)
        if not item:
            return False
        exclusion = self.db.execute(
            "SELECT * FROM exclusions WHERE item_id = ?", (item_id,)
        ).fetchone()
        if exclusion:
            self._refuse_archived_batch(item["batch_id"])
        if exclusion and self._has_deliveries(item["batch_id"]):
            raise StoreError(
                "this batch has been delivered, so the exclusion of "
                f"task {item['external_id']} ({exclusion['reason']}, "
                f"by {exclusion['excluded_by']}) recorded in the "
                "frozen delivery cannot be undone here — undoing it "
                "would leave the task neither delivered nor excluded, "
                "with no way back from the screen; nothing was changed"
            )
        with self.atomic("undoing the exclusion"):
            cur = self.db.execute(
                "DELETE FROM exclusions WHERE item_id = ?", (item_id,)
            )
            if cur.rowcount == 0:
                return False
            self._event(
                item["batch_id"],
                item_id,
                "task_unexcluded",
                actor,
                f"task {item['external_id']}",
            )
        return True

    # ------------------------------------------------------------ item state
