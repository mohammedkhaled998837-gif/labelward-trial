"""Deleting an archived year after its typed confirmation."""

from typing import TYPE_CHECKING

from .store_common import (
    StoreError,
    atomic_press,
    check_no_control_chars,
    entry_date,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_projects_archive_types import ArchiveRow, TombstoneRow

if TYPE_CHECKING:
    from .store_instructions_types import InstructionSetRow
    from .store_projects_types import ProjectRow


class StoreProjectsDeleteMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.
        def _require_actor_reason(
            self, actor: str | None, reason: str | None, action: str
        ) -> None: ...

        def list_archives(self) -> list[ArchiveRow]: ...

        def list_projects(self) -> list[ProjectRow]: ...

        def list_instruction_sets(self) -> list[InstructionSetRow]: ...

    @atomic_press("deleting the fiscal year")
    def delete_year(
        self,
        period: str | None,
        typed_period: str | None,
        reason: str | None,
        actor: str | None,
        today: str | None = None,
    ) -> TombstoneRow:
        check_no_control_chars(period or "", "fiscal year")
        check_no_control_chars(typed_period or "", "fiscal year confirmation")
        self._require_actor_reason(actor, reason, "deletes a fiscal year")
        period = (period or "").strip()
        if (typed_period or "").strip() != period:
            raise StoreError(
                f"type the fiscal year {period} exactly to confirm; "
                "deletion is final and nothing was deleted"
            )
        start, end, _children = self._period_bounds("year", period)
        archives = [
            a
            for a in self.list_archives()
            if a["period"] == period and a["verified_at"]
        ]
        if not archives:
            raise StoreError(
                f"no verified archive exists for {period}; "
                "archive and verify the year first. "
                "Nothing was deleted"
            )
        archive = archives[-1]
        today = recorded_date(today, "today") or entry_date()
        if today <= archive["retention_until"]:
            raise StoreError(
                f"retention for {period} runs until "
                f"{archive['retention_until']}; deletion is refused "
                f"on {today}. Nothing was deleted"
            )
        batch_ids: list[int] = []
        for batch in self.list_batches():
            created = batch.get("recorded_date") or (batch["created_at"] or "")[:10]
            if start <= created <= end:
                batch_ids.append(batch["id"])
        retained: list[str] = []
        for labeler in self.list_labelers():
            retained.append(labeler["name"])
        for project in self.list_projects():
            retained.append(f"project {project['name']}")
        for iset in self.list_instruction_sets():
            retained.append(f"instructions {iset['name']}")
        retained_text = ", ".join(retained) or "none"
        with self.atomic("deleting the fiscal year"):
            if batch_ids:
                marks = ",".join("?" * len(batch_ids))
                item_ids = [
                    int(r["id"])
                    for r in self.db.execute(
                        f"SELECT id FROM items WHERE batch_id IN ({marks})", batch_ids
                    )
                ]
                if item_ids:
                    imarks = ",".join("?" * len(item_ids))
                    assignment_ids = [
                        r["id"]
                        for r in self.db.execute(
                            f"SELECT id FROM assignments WHERE item_id IN ({imarks})",
                            item_ids,
                        )
                    ]
                    if assignment_ids:
                        amarks = ",".join("?" * len(assignment_ids))
                        submission_ids = [
                            r["id"]
                            for r in self.db.execute(
                                "SELECT id FROM submissions WHERE "
                                f"assignment_id IN ({amarks})",
                                assignment_ids,
                            )
                        ]
                        if submission_ids:
                            smarks = ",".join("?" * len(submission_ids))
                            self.db.execute(
                                "DELETE FROM submission_history "
                                f"WHERE submission_id IN ({smarks})",
                                submission_ids,
                            )
                        self.db.execute(
                            "DELETE FROM rework_requests WHERE "
                            f"assignment_id IN ({amarks})",
                            assignment_ids,
                        )
                        self.db.execute(
                            "DELETE FROM submissions WHERE "
                            f"assignment_id IN ({amarks})",
                            assignment_ids,
                        )
                    for table in (
                        "cancelled_annotations",
                        "adjudications",
                        "accepted_singles",
                        "exclusions",
                        "training_exercises",
                        "gold_tasks",
                        "predictions",
                    ):
                        self.db.execute(
                            f"DELETE FROM {table} WHERE item_id IN ({imarks})", item_ids
                        )
                    self.db.execute(
                        f"DELETE FROM assignments WHERE item_id IN ({imarks})", item_ids
                    )
                    self.db.execute(
                        f"DELETE FROM items WHERE id IN ({imarks})", item_ids
                    )
                for table in (
                    "final_corrections",
                    "deliveries",
                    "delivery_versions",
                    "events",
                ):
                    self.db.execute(
                        f"DELETE FROM {table} WHERE batch_id IN ({marks})", batch_ids
                    )
                self.db.execute(
                    f"DELETE FROM import_reports WHERE batch_id IN ({marks})", batch_ids
                )
                self.db.execute(f"DELETE FROM batches WHERE id IN ({marks})", batch_ids)
            self.db.execute(
                "DELETE FROM issued_period_reports WHERE "
                "period_start >= ? AND period_end <= ?",
                (start, end),
            )
            cur = self.db.execute(
                "INSERT INTO tombstones (period, archive_id, "
                "manifest_sha256, reason, actor, created_at, "
                "retained_shared) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    period,
                    archive["id"],
                    archive["manifest_sha256"],
                    (reason or "").strip(),
                    (actor or "").strip(),
                    now_iso(),
                    retained_text,
                ),
            )
            tombstone_id = cur.lastrowid
            self._event(
                None,
                None,
                "year-deleted",
                actor,
                f"{period} deleted after retention "
                f"{archive['retention_until']}; archive "
                f"{archive['path']} manifest "
                f"{archive['manifest_sha256']}; retained "
                f"shared: {retained_text}",
            )
        row = self.db.execute(
            "SELECT * FROM tombstones WHERE id = ?", (tombstone_id,)
        ).fetchone()
        if row is None:
            raise StoreError(
                f"tombstone for {period} was not recorded; "
                "check the Periods page before trying again"
            )
        return {
            "id": int(row["id"]),
            "period": str(row["period"]),
            "archive_id": (
                int(row["archive_id"]) if row["archive_id"] is not None else None
            ),
            "manifest_sha256": str(row["manifest_sha256"]),
            "reason": str(row["reason"]),
            "actor": str(row["actor"]),
            "created_at": str(row["created_at"]),
            "retained_shared": str(row["retained_shared"]),
        }
