"""Batch and labeler upkeep: rename, delete, unassign."""

from typing import TYPE_CHECKING

from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    atomic_press,
    batch_kind_decision_events,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    identity_key,
    now_iso,
)

if TYPE_CHECKING:
    pass
from .store_work_manage_types import (
    BatchIdentityDecisionRow4040,
    StoreWorkManageContract,
)


class StoreWorkManageBatchesMixin(StoreWorkManageContract):
    def rename_batch(
        self, batch_id: int, new_name: str | None, actor: str | None = None
    ) -> None:
        check_no_control_chars(actor or "", "who renames the batch")
        old = self.get_batch(batch_id)
        if not old:
            raise StoreError("batch not found; nothing was renamed")
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "its name")
        check_no_control_chars(new_name or "", "batch name")
        new_name = canonical_name(new_name)
        if not new_name:
            raise StoreError("batch name is required")
        check_name_length(new_name, "batch name")
        existing = next(
            (
                row
                for row in self.db.execute(
                    "SELECT id, name FROM batches WHERE id != ?", (batch_id,)
                )
                if identity_key(row["name"]) == identity_key(new_name)
            ),
            None,
        )
        if existing:
            raise StoreError(
                f"a batch named {existing['name']!r} already exists "
                f"(#{existing['id']}); nothing was renamed"
            )
        with self.db:
            self.db.execute(
                "UPDATE batches SET name = ? WHERE id = ?",
                (new_name, batch_id),
            )
            self._event(
                batch_id,
                None,
                "batch_renamed",
                actor,
                f"{old['name']!r} -> {new_name!r}",
            )

    @atomic_press("deleting the batch")
    def delete_batch(self, batch_id: int, confirm_name: str | None) -> None:
        """Reverse an import entirely (the file may then be re-imported)."""
        check_no_control_chars(confirm_name or "", "batch name confirmation")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError("batch not found")
        # An archived batch is read-only like a rename: deleting it
        # would erase a closed month out from under its archive.
        # Restore it first, with actor and reason on record.
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "the batch itself, by deleting it")
        if (confirm_name or "").strip() != batch["name"]:
            raise StoreError("type the batch name exactly to reverse this import")
        with self.atomic("deleting the batch"):
            item_ids = [
                int(r["id"])
                for r in self.db.execute(
                    "SELECT id FROM items WHERE batch_id = ?", (batch_id,)
                )
            ]
            for item_id in item_ids:
                self.db.execute(
                    "DELETE FROM submission_history WHERE submission_id IN "
                    "(SELECT id FROM submissions WHERE item_id = ?)",
                    (item_id,),
                )
                self.db.execute(
                    "DELETE FROM rework_requests WHERE assignment_id IN "
                    "(SELECT id FROM assignments WHERE item_id = ?)",
                    (item_id,),
                )
                for table in (
                    "submissions",
                    "assignments",
                    "cancelled_annotations",
                    "adjudications",
                    "accepted_singles",
                    "exclusions",
                ):
                    self.db.execute(
                        f"DELETE FROM {table} WHERE item_id = ?", (item_id,)
                    )
            self.db.execute(
                "DELETE FROM final_corrections WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute("DELETE FROM deliveries WHERE batch_id = ?", (batch_id,))
            self.db.execute(
                "DELETE FROM delivery_versions WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "UPDATE import_reports SET batch_id = NULL, reversed_at = ? "
                "WHERE batch_id = ?",
                (now_iso(), batch_id),
            )
            self.db.execute(
                "DELETE FROM delivery_checklist_history WHERE item_id IN "
                "(SELECT id FROM delivery_checklist_items WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM delivery_checklist_items WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM client_feedback_history WHERE item_id IN "
                "(SELECT id FROM client_feedback_items WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM client_feedback_items WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM guideline_version_history WHERE version_id IN "
                "(SELECT id FROM guideline_versions WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM guideline_version_acks WHERE version_id IN "
                "(SELECT id FROM guideline_versions WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM guideline_versions WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute("DELETE FROM item_notes WHERE batch_id = ?", (batch_id,))
            self.db.execute(
                "DELETE FROM rework_queue_history WHERE entry_id IN "
                "(SELECT id FROM rework_queue_items WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM rework_queue_items WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM calibration_history WHERE entry_id IN "
                "(SELECT id FROM calibration_entries WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM calibration_entries WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM quality_gate_history WHERE entry_id IN "
                "(SELECT id FROM quality_gates WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM quality_gates WHERE batch_id = ?",
                (batch_id,),
            )
            # Registers built on this batch alone go with it, or the
            # foreign keys stop the reversal halfway: training
            # exercises, the review sample and its items, the review
            # target/packet register with its history, and the span
            # review queue with its history. The training session
            # itself is the labeler's record and stays.
            self.db.execute(
                "DELETE FROM training_exercises WHERE batch_id = ?",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM review_sample_items WHERE sample_id IN "
                "(SELECT id FROM review_samples WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM review_samples WHERE batch_id = ?", (batch_id,)
            )
            self.db.execute(
                "DELETE FROM review_sla_history WHERE target_id IN "
                "(SELECT id FROM review_sla_targets WHERE batch_id = ?) "
                "OR entry_id IN "
                "(SELECT id FROM review_sla_entries WHERE batch_id = ?)",
                (batch_id, batch_id),
            )
            self.db.execute(
                "DELETE FROM review_sla_targets WHERE batch_id = ?", (batch_id,)
            )
            self.db.execute(
                "DELETE FROM review_sla_entries WHERE batch_id = ?", (batch_id,)
            )
            self.db.execute(
                "DELETE FROM span_review_history WHERE entry_id IN "
                "(SELECT id FROM span_review_items WHERE batch_id = ?)",
                (batch_id,),
            )
            self.db.execute(
                "DELETE FROM span_review_items WHERE batch_id = ?", (batch_id,)
            )
            self.db.execute("DELETE FROM gold_tasks WHERE batch_id = ?", (batch_id,))
            self.db.execute("DELETE FROM predictions WHERE batch_id = ?", (batch_id,))
            self.db.execute("DELETE FROM items WHERE batch_id = ?", (batch_id,))
            self.db.execute("DELETE FROM batches WHERE id = ?", (batch_id,))
            self._event(
                None,
                None,
                "batch_deleted",
                None,
                f"batch {batch['name']!r} import reversed",
            )

    def list_deleted_batches(self) -> list[EventRow]:
        """Every recorded batch deletion (reversed import), newest
        first: the register the deleted-batches sheet prints."""
        return [
            event_row(row)
            for row in self.db.execute(
                "SELECT * FROM events WHERE kind = 'batch_deleted' ORDER BY id DESC"
            )
        ]

    def list_batch_identity_decision_events4040(
        self,
    ) -> list[BatchIdentityDecisionRow4040]:
        """Every recorded batch rename and deletion across batches,
        newest first; a deleted batch joins to no name, so its
        recorded detail carries the name it had."""
        return batch_kind_decision_events(self.db, ["batch_renamed", "batch_deleted"])

    def rename_labeler(self, labeler_id: int, new_name: str | None) -> None:
        self._refuse_labeler_delivered([labeler_id], "the labeler name")
        check_no_control_chars(new_name or "", "labeler name")
        new_name = (new_name or "").strip()
        if not new_name:
            raise StoreError("labeler name is required")
        existing = self.db.execute(
            "SELECT id FROM labelers WHERE name = ? AND id != ?",
            (new_name, labeler_id),
        ).fetchone()
        if existing:
            raise StoreError(f"a labeler named {new_name!r} already exists")
        with self.db:
            self.db.execute(
                "UPDATE labelers SET name = ? WHERE id = ?",
                (new_name, labeler_id),
            )

    def remove_assignment(self, assignment_id: int) -> bool:
        assignment = self.get_assignment(assignment_id)
        if not assignment:
            return False  # already removed
        if assignment["status"] != "pending":
            raise StoreError(
                "only a pending assignment can be removed; submitted work "
                "is corrected by resubmission or sent back for rework"
            )
        self._refuse_archived_batch(assignment["batch_id"])
        # A withdrawn label returns the assignment to pending but its
        # submission (and any send-back) stays on record; deleting the
        # assignment would destroy that history, so refuse by name.
        recorded = self.db.execute(
            "SELECT (SELECT COUNT(*) FROM submissions "
            "WHERE assignment_id = ?) + (SELECT COUNT(*) FROM "
            "rework_requests WHERE assignment_id = ?) AS n",
            (assignment_id, assignment_id),
        ).fetchone()["n"]
        if recorded:
            raise StoreError(
                f"task {assignment['external_id']} cannot be unassigned "
                f"from {assignment['labeler_name']}: a withdrawn label "
                "is kept in history for this assignment, and removing "
                "it would delete that record; nothing was removed"
            )
        with self.db:
            self.db.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "assignment_removed",
                None,
                f"task {assignment['external_id']} unassigned from "
                f"{assignment['labeler_name']}",
            )
        return True
