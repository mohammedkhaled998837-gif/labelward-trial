"""Guideline version storage (guideline_version.py)."""

import sqlite3
from typing import TypedDict

from .guideline_version import (
    AckRow,
    GuidelineReport,
    VersionRow,
    guideline_csv,
    guideline_report,
)
from .store_common import (
    StoreError,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
    recorded_date,
    set_withdrawn,
)
from .store_contract import StoreContract
from .store_guideline_ack import AckValues as AckValues
from .store_guideline_ack import StoreGuidelineAckMixin
from .store_row_lookup import batch_row


class GuidelineDecisionRow(TypedDict):
    decision: str
    batch: str
    version: str
    acknowledgement: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


VersionValues = tuple[str, str, str]


class StoreGuidelineVersionMixin(StoreGuidelineAckMixin, StoreContract):
    def _guideline_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _assigned_labelers(self, batch_id: int) -> list[str]:
        return [
            str(r["name"])
            for r in self.db.execute(
                "SELECT DISTINCT l.name AS name FROM assignments a "
                "JOIN labelers l ON l.id = a.labeler_id "
                "WHERE a.batch_id = ? ORDER BY l.name",
                (batch_id,),
            )
        ]

    @staticmethod
    def _actor(actor: str) -> str:
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("recorded by is blank; nothing was saved")
        return actor

    @staticmethod
    def _version_fields(
        version: str, effective_date: str, summary: str
    ) -> VersionValues:
        for value, what in (
            (version, "guideline version"),
            (summary, "guideline summary"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        version = canonical_name(version)
        summary = canonical_name(summary)
        if not version:
            raise StoreError("guideline version is blank; nothing was saved")
        if not summary:
            raise StoreError(
                "what changed in this guideline version is blank; nothing was saved"
            )
        effective = recorded_date(effective_date, "guideline effective date")
        if effective is None:
            raise StoreError("guideline effective date is blank; nothing was saved")
        return (version, effective, summary)

    def _version_duplicate(
        self, batch_id: int, version: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id, version FROM guideline_versions "
            "WHERE batch_id = ? AND withdrawn_at IS NULL",
            (batch_id,),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["version"])
            ) == identity_key(version):
                raise StoreError(
                    f"guideline version {version!r} is already recorded "
                    "for this batch; nothing was saved"
                )

    def add_guideline_version(
        self,
        batch_id: int,
        version: str,
        effective_date: str,
        summary: str,
        actor: str,
    ) -> int:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        values = self._version_fields(version, effective_date, summary)
        actor = self._actor(actor)
        self._version_duplicate(batch_id, values[0])
        cur = self.db.execute(
            "INSERT INTO guideline_versions (batch_id, version, "
            "effective_date, summary, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _version_row(self, batch_id: int, version_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM guideline_versions WHERE id = ? AND batch_id = ?",
            "guideline version",
            entry_id=version_id,
            batch_id=batch_id,
        )

    def correct_guideline_version(
        self,
        batch_id: int,
        version_id: int,
        version: str,
        effective_date: str,
        summary: str,
        reason: str,
        actor: str,
    ) -> None:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._version_row(batch_id, version_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this guideline version is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._version_fields(version, effective_date, summary)
        reason = canonical_name(reason)
        actor = self._actor(actor)
        if not reason:
            raise StoreError("a correction needs a reason; nothing was changed")
        self._version_duplicate(batch_id, values[0], exclude_id=version_id)
        old = f"{row['version']} / {row['effective_date']}"
        new = f"{values[0]} / {values[1]}"
        self.db.execute(
            "UPDATE guideline_versions SET version = ?, "
            "effective_date = ?, summary = ? WHERE id = ?",
            (*values, version_id),
        )
        self._guideline_history(version_id, None, old, new, reason, actor)
        self.db.commit()

    def _guideline_history(
        self,
        version_id: int,
        ack_id: int | None,
        old: str,
        new: str,
        reason: str,
        actor: str,
    ) -> None:
        self.db.execute(
            "INSERT INTO guideline_version_history (version_id, ack_id, "
            "old_value, new_value, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (version_id, ack_id, old, new, reason, actor, now_iso()),
        )

    def _version_withdraw(
        self, batch_id: int, version_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._version_row(batch_id, version_id)
        reason = canonical_name(reason)
        actor = self._actor(actor)
        if not reason:
            raise StoreError("this needs a reason; nothing was changed")
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this guideline version is already withdrawn; nothing was changed"
            )
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError(
                    "this guideline version is not withdrawn; nothing was changed"
                )
            self._version_duplicate(
                batch_id, str(row["version"]), exclude_id=version_id
            )
            for ack in self.db.execute(
                "SELECT labeler_name, state, ack_date "
                "FROM guideline_version_acks WHERE version_id = ? "
                "AND withdrawn_at IS NULL ORDER BY id",
                (version_id,),
            ):
                self._refuse_left_ack(
                    str(ack["labeler_name"]),
                    str(ack["state"]),
                    ack["ack_date"],
                )
        set_withdrawn(
            self.db,
            "guideline_versions",
            version_id,
            withdraw=withdraw,
            reason=reason,
            actor=actor,
        )
        self._guideline_history(
            version_id,
            None,
            "withdrawn" if not withdraw else "standing",
            "withdrawn" if withdraw else "standing",
            reason,
            actor,
        )
        self.db.commit()

    def withdraw_guideline_version(
        self, batch_id: int, version_id: int, reason: str, actor: str
    ) -> None:
        self._version_withdraw(batch_id, version_id, reason, actor, True)

    def restore_guideline_version(
        self, batch_id: int, version_id: int, reason: str, actor: str
    ) -> None:
        self._version_withdraw(batch_id, version_id, reason, actor, False)

    def guideline_version(self, batch_id: int) -> GuidelineReport:
        self._guideline_batch(batch_id)
        versions: list[VersionRow] = []
        for r in self.db.execute(
            "SELECT * FROM guideline_versions WHERE batch_id = ? ORDER BY id",
            (batch_id,),
        ):
            acks: list[AckRow] = [
                {
                    "id": int(a["id"]),
                    "version_id": int(a["version_id"]),
                    "labeler_name": str(a["labeler_name"]),
                    "state": str(a["state"]),
                    "ack_date": a["ack_date"],
                    "note": a["note"],
                    "withdrawn": a["withdrawn_at"] is not None,
                }
                for a in self.db.execute(
                    "SELECT * FROM guideline_version_acks "
                    "WHERE version_id = ? ORDER BY id",
                    (int(r["id"]),),
                )
            ]
            versions.append(
                {
                    "id": int(r["id"]),
                    "version": str(r["version"]),
                    "effective_date": str(r["effective_date"]),
                    "summary": str(r["summary"]),
                    "withdrawn": r["withdrawn_at"] is not None,
                    "acks": acks,
                }
            )
        return guideline_report(versions, self._assigned_labelers(batch_id))

    def guideline_version_csv(self, batch_id: int) -> str:
        return guideline_csv(self.guideline_version(batch_id))

    def list_guideline_decision_events(self) -> list[GuidelineDecisionRow]:
        """Every version/acknowledgement correction, withdrawal,
        and restore decision, newest first, as recorded."""
        rows = self.db.execute(
            "SELECT h.ack_id, h.old_value, h.new_value, h.reason, "
            "h.actor, h.created_at, b.name AS batch_name, "
            "v.version AS version_label, a.labeler_name "
            "FROM guideline_version_history h "
            "JOIN guideline_versions v ON v.id = h.version_id "
            "JOIN batches b ON b.id = v.batch_id "
            "LEFT JOIN guideline_version_acks a ON a.id = h.ack_id "
            "ORDER BY h.id DESC"
        ).fetchall()
        events: list[GuidelineDecisionRow] = []
        for row in rows:
            subject = "acknowledgement" if row["ack_id"] is not None else "version"
            if row["new_value"] == "withdrawn":
                action = "withdrawn"
            elif row["old_value"] == "withdrawn":
                action = "restored"
            else:
                action = "corrected"
            events.append(
                {
                    "decision": f"{subject} {action}",
                    "batch": str(row["batch_name"]),
                    "version": str(row["version_label"]),
                    "acknowledgement": str(row["labeler_name"] or ""),
                    "old_value": str(row["old_value"]),
                    "new_value": str(row["new_value"]),
                    "reason": str(row["reason"]),
                    "actor": str(row["actor"]),
                    "created_at": str(row["created_at"]),
                }
            )
        return events
