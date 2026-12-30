"""The withdraw/restore press client feedback and the checklist share.

Reason and actor required, wrong-state refused by name, restore
re-checks the register's duplicate rule, item and history rows change
in one commit. Table names and noun are closed literals; each
register keeps its own batch/archived/row checks before calling here.
"""

import sqlite3
from collections.abc import Callable
from typing import Literal

from .store_common import StoreError, canonical_name, now_iso

ItemsTable = Literal["client_feedback_items", "delivery_checklist_items"]
HistoryTable = Literal["client_feedback_history", "delivery_checklist_history"]
ItemNoun = Literal["feedback item", "checklist item"]


def withdraw_or_restore(
    db: sqlite3.Connection,
    *,
    items_table: ItemsTable,
    history_table: HistoryTable,
    noun: ItemNoun,
    withdrawn_at: object,
    item_id: int,
    withdraw: bool,
    reason: str,
    actor: str,
    check_duplicate: Callable[[], None],
) -> None:
    reason = canonical_name(reason)
    actor = canonical_name(actor)
    if not reason or not actor:
        raise StoreError("this needs a reason and who did it; nothing was changed")
    if withdraw and withdrawn_at is not None:
        raise StoreError(f"this {noun} is already withdrawn; nothing was changed")
    if not withdraw:
        if withdrawn_at is None:
            raise StoreError(f"this {noun} is not withdrawn; nothing was changed")
        check_duplicate()
    if withdraw:
        db.execute(
            f"UPDATE {items_table} SET withdrawn_at = ?, "
            "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
            (now_iso(), actor, reason, item_id),
        )
    else:
        db.execute(
            f"UPDATE {items_table} SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (item_id,),
        )
    db.execute(
        f"INSERT INTO {history_table} (item_id, old_value, "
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
    db.commit()
