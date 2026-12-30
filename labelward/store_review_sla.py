"""Review turnaround storage (review_sla.py)."""

import sqlite3
from typing import TypedDict

from .queue_common import history_action
from .review_sla import (
    EntryRow,
    ReviewSlaReport,
    TargetRow,
    review_sla_csv,
    review_sla_report,
)
from .store_common import (
    StoreError,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_review_sla_entries import EntryValues as EntryValues
from .store_review_sla_entries import StoreReviewSlaEntriesMixin
from .store_row_lookup import batch_row

TargetValues = tuple[int, str, str, str]


class ReviewSlaDecisionRow3973(TypedDict):
    action: str
    subject: str
    batch_name: str
    detail: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


_ARABIC_INDIC = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789"
)


class StoreReviewSlaMixin(StoreReviewSlaEntriesMixin, StoreContract):
    def _sla_batch(self, batch_id: int, write: bool = False) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if write:
            self._refuse_archived_batch(batch_id)

    @staticmethod
    def _sla_actor(actor: str) -> str:
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("recorded by is blank; nothing was saved")
        return actor

    @staticmethod
    def _sla_reason(reason: str) -> str:
        reason = canonical_name(reason)
        if not reason:
            raise StoreError("this needs a reason; nothing was changed")
        return reason

    @staticmethod
    def _target_fields(
        target_days: str, basis: str, decided_by: str, effective_date: str
    ) -> TargetValues:
        for value, what in (
            (basis, "target basis"),
            (decided_by, "target decided by"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        check_no_control_chars(target_days, "target days")
        text = target_days.strip(" \t").translate(_ARABIC_INDIC)
        if not text or not (text.isascii() and text.isdigit()):
            raise StoreError(
                "target days must be a whole number of days the "
                "leader declares; nothing was saved"
            )
        days = int(text)
        if days < 1:
            raise StoreError("target days must be at least 1; nothing was saved")
        basis = canonical_name(basis)
        decided_by = canonical_name(decided_by)
        if not basis:
            raise StoreError(
                "the basis for this review target is blank; nothing was saved"
            )
        if not decided_by:
            raise StoreError(
                "who decided this review target is blank; nothing was saved"
            )
        effective = recorded_date(effective_date, "target effective date")
        if effective is None:
            raise StoreError("target effective date is blank; nothing was saved")
        return (days, basis, decided_by, effective)

    def _sla_history(
        self,
        target_id: int | None,
        entry_id: int | None,
        old: str,
        new: str,
        reason: str,
        actor: str,
    ) -> None:
        self.db.execute(
            "INSERT INTO review_sla_history (target_id, entry_id, "
            "old_value, new_value, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (target_id, entry_id, old, new, reason, actor, now_iso()),
        )

    def add_review_sla_target(
        self,
        batch_id: int,
        target_days: str,
        basis: str,
        decided_by: str,
        effective_date: str,
        actor: str,
    ) -> int:
        self._sla_batch(batch_id, write=True)
        values = self._target_fields(target_days, basis, decided_by, effective_date)
        actor = self._sla_actor(actor)
        cur = self.db.execute(
            "INSERT INTO review_sla_targets (batch_id, target_days, "
            "basis, decided_by, effective_date, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _target_row(self, batch_id: int, target_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM review_sla_targets WHERE id = ? AND batch_id = ?",
            "review target",
            entry_id=target_id,
            batch_id=batch_id,
        )

    def correct_review_sla_target(
        self,
        batch_id: int,
        target_id: int,
        target_days: str,
        basis: str,
        decided_by: str,
        effective_date: str,
        reason: str,
        actor: str,
    ) -> None:
        self._sla_batch(batch_id, write=True)
        row = self._target_row(batch_id, target_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this review target is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._target_fields(target_days, basis, decided_by, effective_date)
        reason = self._sla_reason(reason)
        actor = self._sla_actor(actor)
        old = f"{row['target_days']} days / {row['effective_date']}"
        new = f"{values[0]} days / {values[3]}"
        self.db.execute(
            "UPDATE review_sla_targets SET target_days = ?, basis = ?, "
            "decided_by = ?, effective_date = ? WHERE id = ?",
            (*values, target_id),
        )
        self._sla_history(target_id, None, old, new, reason, actor)
        self.db.commit()

    def _target_withdraw(
        self, batch_id: int, target_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._sla_batch(batch_id, write=True)
        row = self._target_row(batch_id, target_id)
        reason = self._sla_reason(reason)
        actor = self._sla_actor(actor)
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this review target is already withdrawn; nothing was changed"
            )
        if not withdraw and row["withdrawn_at"] is None:
            raise StoreError("this review target is not withdrawn; nothing was changed")
        if withdraw:
            self.db.execute(
                "UPDATE review_sla_targets SET withdrawn_at = ?, "
                "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
                (now_iso(), actor, reason, target_id),
            )
        else:
            self.db.execute(
                "UPDATE review_sla_targets SET withdrawn_at = NULL, "
                "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
                (target_id,),
            )
        self._sla_history(
            target_id,
            None,
            "withdrawn" if not withdraw else "standing",
            "withdrawn" if withdraw else "standing",
            reason,
            actor,
        )
        self.db.commit()

    def withdraw_review_sla_target(
        self, batch_id: int, target_id: int, reason: str, actor: str
    ) -> None:
        self._target_withdraw(batch_id, target_id, reason, actor, True)

    def restore_review_sla_target(
        self, batch_id: int, target_id: int, reason: str, actor: str
    ) -> None:
        self._target_withdraw(batch_id, target_id, reason, actor, False)

    def review_sla(self, batch_id: int) -> ReviewSlaReport:
        self._sla_batch(batch_id)
        targets: list[TargetRow] = [
            {
                "id": int(r["id"]),
                "target_days": int(r["target_days"]),
                "basis": str(r["basis"]),
                "decided_by": str(r["decided_by"]),
                "effective_date": str(r["effective_date"]),
                "withdrawn": r["withdrawn_at"] is not None,
            }
            for r in self.db.execute(
                "SELECT * FROM review_sla_targets WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]
        entries: list[EntryRow] = [
            {
                "id": int(r["id"]),
                "reference": str(r["reference"]),
                "ready_date": str(r["ready_date"]),
                "state": str(r["state"]),
                "reviewed_date": r["reviewed_date"],
                "reviewer": str(r["reviewer"]),
                "note": r["note"],
                "withdrawn": r["withdrawn_at"] is not None,
                "turnaround_days": None,
                "verdict": "",
            }
            for r in self.db.execute(
                "SELECT * FROM review_sla_entries WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]
        return review_sla_report(targets, entries)

    def review_sla_csv(self, batch_id: int) -> str:
        return review_sla_csv(self.review_sla(batch_id))

    def list_review_sla_decision_events3973(
        self,
    ) -> list[ReviewSlaDecisionRow3973]:
        """Every review target/packet correction, withdrawal and
        restore decision across all batches, newest first, as
        recorded."""
        rows: list[ReviewSlaDecisionRow3973] = []
        for r in self.db.execute(
            "SELECT h.target_id, h.old_value, h.new_value, h.reason, "
            "h.actor, h.created_at, "
            "COALESCE(bt.name, be.name) AS batch_name, "
            "t.basis AS target_basis, e.reference AS packet_ref "
            "FROM review_sla_history h "
            "LEFT JOIN review_sla_targets t ON t.id = h.target_id "
            "LEFT JOIN batches bt ON bt.id = t.batch_id "
            "LEFT JOIN review_sla_entries e ON e.id = h.entry_id "
            "LEFT JOIN batches be ON be.id = e.batch_id "
            "ORDER BY h.id DESC"
        ):
            old_value = str(r["old_value"])
            new_value = str(r["new_value"])
            action = history_action(old_value, new_value)
            is_target = r["target_id"] is not None
            rows.append(
                {
                    "action": action,
                    "subject": "target" if is_target else "packet",
                    "batch_name": str(r["batch_name"] or ""),
                    "detail": str(r["target_basis"] if is_target else r["packet_ref"]),
                    "old_value": old_value,
                    "new_value": new_value,
                    "reason": str(r["reason"]),
                    "actor": str(r["actor"]),
                    "created_at": str(r["created_at"]),
                }
            )
        return rows
