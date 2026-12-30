"""Delivery checklist storage (delivery_checklist.py)."""

import sqlite3
from typing import TypedDict

from .delivery_checklist import (
    ChecklistReport,
    ChecklistRow,
    checklist_csv,
    checklist_report,
)
from .store_common import (
    StoreError,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row


class ChecklistDecisionRow(TypedDict):
    batch_name: str
    item: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


class StoreDeliveryChecklistMixin(StoreContract):
    def _checklist_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    @staticmethod
    def _checklist_fields(
        item: str,
        owner: str,
        due_date: str,
        state: str,
        done_date: str | None,
        done_by: str | None,
    ) -> tuple[str, str, str, str, str | None, str | None]:
        for value, what in (
            (item, "checklist item"),
            (owner, "checklist owner"),
            (done_by or "", "done by"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        item = canonical_name(item)
        owner = canonical_name(owner)
        if not item:
            raise StoreError("checklist item is blank; nothing was saved")
        if not owner:
            raise StoreError("checklist owner is blank; nothing was saved")
        due = recorded_date(due_date, "checklist due date")
        if due is None:
            raise StoreError("checklist due date is blank; nothing was saved")
        if state not in ("done", "missing"):
            raise StoreError(
                f"checklist state {state!r} is not done or missing; "
                "choose one, nothing was saved"
            )
        done_on = recorded_date(done_date, "done date") if done_date else None
        by = canonical_name(done_by or "") or None
        if state == "done" and (done_on is None or by is None):
            raise StoreError(
                "a done checklist item needs the done date and who "
                "did it; nothing was saved"
            )
        if state == "missing" and (done_on is not None or by is not None):
            raise StoreError(
                "a missing checklist item cannot carry a done date "
                "or done-by; nothing was saved"
            )
        return item, owner, due, state, done_on, by

    def _checklist_duplicate(
        self, batch_id: int, item: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id, item FROM delivery_checklist_items "
            "WHERE batch_id = ? AND withdrawn_at IS NULL",
            (batch_id,),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["item"])
            ) == identity_key(item):
                raise StoreError(
                    f"checklist item {item!r} is already declared "
                    "for this batch; nothing was saved"
                )

    def add_delivery_checklist_item(
        self,
        batch_id: int,
        item: str,
        owner: str,
        due_date: str,
        state: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
    ) -> int:
        self._checklist_batch(batch_id)
        values = self._checklist_fields(
            item, owner, due_date, state, done_date, done_by
        )
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("recorded by is blank; nothing was saved")
        self._checklist_duplicate(batch_id, values[0])
        cur = self.db.execute(
            "INSERT INTO delivery_checklist_items (batch_id, item, "
            "owner, due_date, state, done_date, done_by, created_by, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _checklist_row(self, batch_id: int, item_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM delivery_checklist_items WHERE id = ? AND batch_id = ?",
            "checklist item",
            entry_id=item_id,
            batch_id=batch_id,
        )

    def correct_delivery_checklist_item(
        self,
        batch_id: int,
        item_id: int,
        item: str,
        owner: str,
        due_date: str,
        state: str,
        reason: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
    ) -> None:
        self._checklist_batch(batch_id)
        row = self._checklist_row(batch_id, item_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this checklist item is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._checklist_fields(
            item, owner, due_date, state, done_date, done_by
        )
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError(
                "a correction needs a reason and who made it; nothing was changed"
            )
        self._checklist_duplicate(batch_id, values[0], exclude_id=item_id)
        old = " / ".join(
            str(row[k] or "") for k in ("item", "owner", "due_date", "state")
        )
        new = " / ".join(values[:4])
        self.db.execute(
            "UPDATE delivery_checklist_items SET item = ?, owner = ?, "
            "due_date = ?, state = ?, done_date = ?, done_by = ? "
            "WHERE id = ?",
            (*values, item_id),
        )
        self.db.execute(
            "INSERT INTO delivery_checklist_history (item_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (item_id, old, new, reason, actor, now_iso()),
        )
        self.db.commit()

    def _checklist_withdraw(
        self, batch_id: int, item_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._checklist_batch(batch_id)
        row = self._checklist_row(batch_id, item_id)
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError("this needs a reason and who did it; nothing was changed")
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this checklist item is already withdrawn; nothing was changed"
            )
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError(
                    "this checklist item is not withdrawn; nothing was changed"
                )
            self._checklist_duplicate(batch_id, str(row["item"]), exclude_id=item_id)
        if withdraw:
            self.db.execute(
                "UPDATE delivery_checklist_items SET withdrawn_at = ?, "
                "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
                (now_iso(), actor, reason, item_id),
            )
        else:
            self.db.execute(
                "UPDATE delivery_checklist_items SET withdrawn_at = NULL, "
                "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
                (item_id,),
            )
        self.db.execute(
            "INSERT INTO delivery_checklist_history (item_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                item_id,
                "withdrawn" if not withdraw else "standing",
                "withdrawn" if withdraw else "standing",
                reason,
                actor,
                now_iso(),
            ),
        )
        self.db.commit()

    def withdraw_delivery_checklist_item(
        self, batch_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._checklist_withdraw(batch_id, item_id, reason, actor, True)

    def restore_delivery_checklist_item(
        self, batch_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._checklist_withdraw(batch_id, item_id, reason, actor, False)

    def delivery_checklist(self, batch_id: int) -> ChecklistReport:
        self._checklist_batch(batch_id)
        rows: list[ChecklistRow] = [
            {
                "id": int(r["id"]),
                "item": str(r["item"]),
                "owner": str(r["owner"]),
                "due_date": str(r["due_date"]),
                "state": str(r["state"]),
                "done_date": r["done_date"],
                "done_by": r["done_by"],
                "withdrawn": r["withdrawn_at"] is not None,
            }
            for r in self.db.execute(
                "SELECT * FROM delivery_checklist_items WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]
        return checklist_report(rows)

    def delivery_checklist_csv(self, batch_id: int) -> str:
        return checklist_csv(self.delivery_checklist(batch_id))

    def list_delivery_checklist_decision_events(
        self,
    ) -> list[ChecklistDecisionRow]:
        """Every recorded delivery checklist decision, newest first."""
        return [
            {
                "batch_name": str(r["batch_name"]),
                "item": str(r["item"]),
                "old_value": str(r["old_value"]),
                "new_value": str(r["new_value"]),
                "reason": str(r["reason"]),
                "actor": str(r["actor"]),
                "created_at": str(r["created_at"]),
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, i.item, "
                "h.old_value, h.new_value, h.reason, h.actor, "
                "h.created_at FROM delivery_checklist_history h "
                "JOIN delivery_checklist_items i ON i.id = h.item_id "
                "JOIN batches b ON b.id = i.batch_id "
                "ORDER BY h.id DESC"
            )
        ]
