"""Shift handover notes: open items handed to the next shift.

The leader (or the outgoing shift) writes the shift label, who
hands over to whom, a note, and each open item with a named owner.
Nothing is preselected: a blank shift, name, note, item, or owner
is refused by name. The incoming shift acknowledges the handover
once, then closes items as they finish; a closed item can be
reopened with a reason. Counts and the done percent come from the
standing items only; no standing items means the percent is
undefined, never 0. Percent is Decimal.
"""

import io
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    _csv_cell,
    identity_key,
    now_iso,
)
from .store_common import required_name as _required
from .store_contract import StoreContract


class HandoverItemRow(TypedDict):
    """One open item handed to the next shift."""

    id: int
    handover_id: int
    item_text: str
    owner: str
    created_by: str
    created_at: str
    done_by: str | None
    done_at: str | None
    reopened_reason: str | None
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None


class HandoverRow(TypedDict):
    """One handover with its items and open/done counts."""

    id: int
    shift_label: str
    from_name: str
    to_name: str
    note: str
    created_by: str
    created_at: str
    acknowledged_by: str | None
    acknowledged_at: str | None
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None
    items: list[HandoverItemRow]
    open_count: int
    done_count: int
    done_percent: str | None


class StoreHandoverMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    def _refuse_left_receiver(self, person: str, role: str) -> None:
        """New handover work for a labeler recorded as left is
        refused by name, mirroring new assignments; a person who
        is not a registered labeler is not refused, and the
        outgoing sender may already have left."""
        for row in self.db.execute(
            "SELECT name, status, left_date, left_at, left_reason FROM labelers"
        ):
            if identity_key(str(row["name"])) == identity_key(person) and (
                row["status"] == "left"
            ):
                raise StoreError(
                    f"{row['name']} left the team "
                    f"({row['left_date'] or row['left_at']}: "
                    f"{row['left_reason']}) and takes no new handover "
                    f"work as {role}; reactivate the labeler first if "
                    "that record is wrong; nothing was saved"
                )

    def create_handover(
        self,
        shift_label: str,
        *,
        from_name: str,
        to_name: str,
        note: str,
        created_by: str,
    ) -> int:
        shift = _required(shift_label, "the shift label")
        sender = _required(from_name, "who hands over")
        receiver = _required(to_name, "who takes over")
        clean_note = _required(note, "the handover note")
        actor = _required(created_by, "who wrote the handover")
        self._refuse_left_receiver(receiver, "who takes over")
        for row in self.db.execute(
            "SELECT shift_label, from_name, to_name FROM shift_handovers "
            "WHERE withdrawn_at IS NULL"
        ):
            if (
                identity_key(row["shift_label"]) == identity_key(shift)
                and identity_key(row["from_name"]) == identity_key(sender)
                and identity_key(row["to_name"]) == identity_key(receiver)
            ):
                raise StoreError(
                    f"a standing handover for shift {row['shift_label']!r} "
                    f"from {row['from_name']!r} to {row['to_name']!r} "
                    "already exists; nothing was saved"
                )
        cursor = self.db.execute(
            "INSERT INTO shift_handovers (shift_label, from_name, "
            "to_name, note, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (shift, sender, receiver, clean_note, actor, now_iso()),
        )
        self.db.commit()
        handover_id = int(cursor.lastrowid or 0)
        self._event(None, None, "handover_created", actor, shift)
        return handover_id

    def _handover_row(self, handover_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM shift_handovers WHERE id = ?", (handover_id,)
        ).fetchone()
        if row is None:
            raise StoreError(f"handover {handover_id} not found; nothing was saved")
        return row

    def _standing_handover(self, handover_id: int) -> sqlite3.Row:
        row = self._handover_row(handover_id)
        if row["withdrawn_at"]:
            raise StoreError(
                f"handover {row['shift_label']!r} is withdrawn; restore "
                "it before changing it; nothing was saved"
            )
        return row

    def add_handover_item(
        self, handover_id: int, item_text: str, *, owner: str, created_by: str
    ) -> int:
        self._standing_handover(handover_id)
        text = _required(item_text, "the open item")
        clean_owner = _required(owner, "the item owner")
        actor = _required(created_by, "who wrote the item")
        self._refuse_left_receiver(clean_owner, "the item owner")
        for row in self.db.execute(
            "SELECT item_text FROM handover_items WHERE handover_id = ? "
            "AND withdrawn_at IS NULL",
            (handover_id,),
        ):
            if identity_key(row["item_text"]) == identity_key(text):
                raise StoreError(
                    f"this handover already lists {row['item_text']!r}; "
                    "nothing was saved"
                )
        cursor = self.db.execute(
            "INSERT INTO handover_items (handover_id, item_text, owner, "
            "created_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (handover_id, text, clean_owner, actor, now_iso()),
        )
        self.db.commit()
        return int(cursor.lastrowid or 0)

    def acknowledge_handover(self, handover_id: int, *, actor: str) -> None:
        row = self._standing_handover(handover_id)
        who = _required(actor, "who acknowledges the handover")
        if row["acknowledged_by"]:
            raise StoreError(
                f"handover {row['shift_label']!r} was already "
                f"acknowledged by {row['acknowledged_by']!r}; "
                "nothing was saved"
            )
        self.db.execute(
            "UPDATE shift_handovers SET acknowledged_by = ?, "
            "acknowledged_at = ? WHERE id = ?",
            (who, now_iso(), handover_id),
        )
        self.db.commit()

    def _item_row(self, handover_id: int, item_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM handover_items WHERE id = ? AND handover_id = ?",
            (item_id, handover_id),
        ).fetchone()
        if row is None:
            raise StoreError(f"handover item {item_id} not found; nothing was saved")
        return row

    def close_handover_item(
        self, handover_id: int, item_id: int, *, actor: str
    ) -> None:
        self._standing_handover(handover_id)
        who = _required(actor, "who closed the item")
        item = self._item_row(handover_id, item_id)
        if item["withdrawn_at"]:
            raise StoreError(
                f"item {item['item_text']!r} is withdrawn; restore it "
                "before closing it; nothing was saved"
            )
        if item["done_by"]:
            raise StoreError(
                f"item {item['item_text']!r} was already closed by "
                f"{item['done_by']!r}; nothing was saved"
            )
        self.db.execute(
            "UPDATE handover_items SET done_by = ?, done_at = ?, "
            "reopened_reason = NULL WHERE id = ?",
            (who, now_iso(), item_id),
        )
        self.db.commit()

    def reopen_handover_item(
        self, handover_id: int, item_id: int, *, reason: str, actor: str
    ) -> None:
        self._standing_handover(handover_id)
        why = _required(reason, "why the item reopens")
        _required(actor, "who reopened the item")
        item = self._item_row(handover_id, item_id)
        if item["withdrawn_at"]:
            raise StoreError(
                f"item {item['item_text']!r} is withdrawn; restore it "
                "before reopening it; nothing was saved"
            )
        if not item["done_by"]:
            raise StoreError(
                f"item {item['item_text']!r} is still open; nothing was saved"
            )
        # Reopening resurrects pending work waiting on its owner,
        # the same refusal creating or restoring it already gives.
        self._refuse_left_receiver(str(item["owner"]), "the item owner")
        self.db.execute(
            "UPDATE handover_items SET done_by = NULL, done_at = NULL, "
            "reopened_reason = ? WHERE id = ?",
            (why, item_id),
        )
        self.db.commit()

    def withdraw_handover(self, handover_id: int, reason: str, actor: str) -> None:
        row = self._standing_handover(handover_id)
        why = _required(reason, "why the handover is withdrawn")
        who = _required(actor, "who withdrew the handover")
        self.db.execute(
            "UPDATE shift_handovers SET withdrawn_at = ?, "
            "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
            (now_iso(), who, why, handover_id),
        )
        self.db.commit()
        self._event(None, None, "handover_withdrawn", who, str(row["shift_label"]))

    def restore_handover(self, handover_id: int, reason: str, actor: str) -> None:
        row = self._handover_row(handover_id)
        _required(reason, "why the handover is restored")
        _required(actor, "who restored the handover")
        if not row["withdrawn_at"]:
            raise StoreError(
                f"handover {row['shift_label']!r} is standing; nothing was saved"
            )
        # Restoring resurrects pending work: an unacknowledged
        # handover waits on its receiver, and each standing open
        # item waits on its owner. Neither may be a labeler who
        # has since left, the same refusal creating them gives.
        # A fully acknowledged handover with no open items is
        # history and restores as before.
        if not row["acknowledged_by"]:
            self._refuse_left_receiver(str(row["to_name"]), "who takes over")
        for item in self.db.execute(
            "SELECT owner FROM handover_items WHERE handover_id = ? "
            "AND withdrawn_at IS NULL AND done_by IS NULL",
            (handover_id,),
        ):
            self._refuse_left_receiver(str(item["owner"]), "the item owner")
        for other in self.db.execute(
            "SELECT shift_label, from_name, to_name FROM shift_handovers "
            "WHERE withdrawn_at IS NULL AND id != ?",
            (handover_id,),
        ):
            if (
                identity_key(other["shift_label"]) == identity_key(row["shift_label"])
                and identity_key(other["from_name"]) == identity_key(row["from_name"])
                and identity_key(other["to_name"]) == identity_key(row["to_name"])
            ):
                raise StoreError(
                    "a standing handover for this shift already exists; "
                    "nothing was saved"
                )
        self.db.execute(
            "UPDATE shift_handovers SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (handover_id,),
        )
        self.db.commit()

    def withdraw_handover_item(
        self, handover_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._standing_handover(handover_id)
        why = _required(reason, "why the item is withdrawn")
        who = _required(actor, "who withdrew the item")
        item = self._item_row(handover_id, item_id)
        if item["withdrawn_at"]:
            raise StoreError(
                f"item {item['item_text']!r} is already withdrawn; nothing was saved"
            )
        self.db.execute(
            "UPDATE handover_items SET withdrawn_at = ?, "
            "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
            (now_iso(), who, why, item_id),
        )
        self.db.commit()

    def restore_handover_item(
        self, handover_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._standing_handover(handover_id)
        _required(reason, "why the item is restored")
        _required(actor, "who restored the item")
        item = self._item_row(handover_id, item_id)
        if not item["withdrawn_at"]:
            raise StoreError(
                f"item {item['item_text']!r} is standing; nothing was saved"
            )
        if not item["done_by"]:
            self._refuse_left_receiver(str(item["owner"]), "the item owner")
        for other in self.db.execute(
            "SELECT item_text FROM handover_items WHERE handover_id = ? "
            "AND withdrawn_at IS NULL AND id != ?",
            (handover_id, item_id),
        ):
            if identity_key(other["item_text"]) == identity_key(item["item_text"]):
                raise StoreError(
                    f"this handover already lists {other['item_text']!r}; "
                    "nothing was saved"
                )
        self.db.execute(
            "UPDATE handover_items SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (item_id,),
        )
        self.db.commit()

    def list_handover_decision_events(self) -> list[EventRow]:
        """Every handover creation/withdrawal decision, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('handover_created', 'handover_withdrawn') "
                "ORDER BY id DESC"
            )
        ]

    def get_handover(self, handover_id: int) -> HandoverRow | None:
        row = self.db.execute(
            "SELECT * FROM shift_handovers WHERE id = ?", (handover_id,)
        ).fetchone()
        if row is None:
            return None
        items: list[HandoverItemRow] = [
            {
                "id": int(item["id"]),
                "handover_id": handover_id,
                "item_text": str(item["item_text"]),
                "owner": str(item["owner"]),
                "created_by": str(item["created_by"]),
                "created_at": str(item["created_at"]),
                "done_by": item["done_by"],
                "done_at": item["done_at"],
                "reopened_reason": item["reopened_reason"],
                "withdrawn_at": item["withdrawn_at"],
                "withdrawn_by": item["withdrawn_by"],
                "withdraw_reason": item["withdraw_reason"],
            }
            for item in self.db.execute(
                "SELECT * FROM handover_items WHERE handover_id = ? ORDER BY id",
                (handover_id,),
            )
        ]
        standing = [item for item in items if not item["withdrawn_at"]]
        done = sum(1 for item in standing if item["done_by"])
        percent = (
            format(
                (Decimal(done) * 100 / Decimal(len(standing))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                ),
                "f",
            )
            if standing
            else None
        )
        return {
            "id": handover_id,
            "shift_label": str(row["shift_label"]),
            "from_name": str(row["from_name"]),
            "to_name": str(row["to_name"]),
            "note": str(row["note"]),
            "created_by": str(row["created_by"]),
            "created_at": str(row["created_at"]),
            "acknowledged_by": row["acknowledged_by"],
            "acknowledged_at": row["acknowledged_at"],
            "withdrawn_at": row["withdrawn_at"],
            "withdrawn_by": row["withdrawn_by"],
            "withdraw_reason": row["withdraw_reason"],
            "items": items,
            "open_count": len(standing) - done,
            "done_count": done,
            "done_percent": percent,
        }

    def list_handovers(self) -> list[HandoverRow]:
        return [
            handover
            for row in self.db.execute(
                "SELECT id FROM shift_handovers ORDER BY id DESC"
            )
            if (handover := self.get_handover(int(row["id"]))) is not None
        ]

    def handover_csv(self, handover_id: int) -> bytes:
        handover = self.get_handover(handover_id)
        if handover is None:
            raise StoreError(f"handover {handover_id} not found")
        out = io.StringIO()
        writer = csv_writer(out, lineterminator="\n")
        writer.writerow(
            [
                "shift",
                "from",
                "to",
                "acknowledged_by",
                "item",
                "owner",
                "state",
                "done_by",
                "done_at",
            ]
        )
        for item in handover["items"]:
            if item["withdrawn_at"]:
                state = "withdrawn"
            elif item["done_by"]:
                state = "done"
            else:
                state = "open"
            writer.writerow(
                [
                    _csv_cell(handover["shift_label"]),
                    _csv_cell(handover["from_name"]),
                    _csv_cell(handover["to_name"]),
                    _csv_cell(handover["acknowledged_by"] or ""),
                    _csv_cell(item["item_text"]),
                    _csv_cell(item["owner"]),
                    state,
                    _csv_cell(item["done_by"] or ""),
                    item["done_at"] or "",
                ]
            )
        return out.getvalue().encode()
