"""Calibration session storage (calibration.py)."""

import sqlite3
from typing import TypedDict

from .calibration import (
    CalibrationReport,
    CalibrationRow,
    calibration_csv,
    calibration_report,
)
from .queue_common import history_action
from .store_common import (
    StoreError,
    actual_date,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row

Values = tuple[str, str, str, int, str, str | None, str]


class CalibrationDecisionRow3957(TypedDict):
    action: str
    batch_name: str
    session_ref: str
    external_id: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


class StoreCalibrationMixin(StoreContract):
    def _calibration_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _refuse_left_facilitator(self, facilitator: str, held: str) -> None:
        """A session dated after its facilitator left cannot have happened.

        A registered labeler recorded as left no longer works here,
        so a calibration session she facilitated after the left date
        is refused naming both dates. One dated on or before she
        left is history and still records, and an unregistered
        facilitator is not refused.
        """
        for row in self.db.execute(
            "SELECT name, status, left_date, left_reason FROM labelers"
        ):
            if identity_key(str(row["name"])) != identity_key(facilitator):
                continue
            left_date = str(row["left_date"] or "")
            if row["status"] == "left" and left_date and held > left_date:
                raise StoreError(
                    f"{row['name']} is recorded as left on {left_date} "
                    f"({row['left_reason']}), so a calibration session "
                    f"dated {held} facilitated by them cannot have "
                    "happened; nothing was saved"
                )
            return

    def _calibration_fields(
        self,
        batch_id: int,
        session_ref: str,
        session_date: str,
        facilitator: str,
        item_id: int,
        outcome: str,
        agreed_label: str | None,
        note: str,
    ) -> Values:
        for value, what in (
            (session_ref, "calibration session reference"),
            (facilitator, "calibration facilitator"),
            (agreed_label or "", "calibration agreed label"),
            (note, "calibration discussion note"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        item = self.db.execute(
            "SELECT id FROM items WHERE id = ? AND batch_id = ?",
            (item_id, batch_id),
        ).fetchone()
        if item is None:
            raise StoreError("this task is not in this batch; nothing was saved")
        ref = canonical_name(session_ref)
        facilitator = canonical_name(facilitator)
        note = canonical_name(note)
        label = canonical_name(agreed_label or "") or None
        if not ref:
            raise StoreError(
                "calibration session reference is blank; nothing was saved"
            )
        if not facilitator:
            raise StoreError("calibration facilitator is blank; nothing was saved")
        if not note:
            raise StoreError("calibration discussion note is blank; nothing was saved")
        held = actual_date(session_date, "calibration session date")
        if held is None:
            raise StoreError("calibration session date is blank; nothing was saved")
        self._refuse_left_facilitator(facilitator, held)
        if outcome not in ("consensus", "discussing"):
            raise StoreError(
                f"calibration outcome {outcome!r} is not consensus or "
                "discussing; choose one, nothing was saved"
            )
        if outcome == "consensus" and label is None:
            raise StoreError("consensus needs the agreed label; nothing was saved")
        if outcome == "discussing" and label is not None:
            raise StoreError(
                "a task still discussing cannot carry an agreed label; "
                "nothing was saved"
            )
        return (ref, held, facilitator, item_id, outcome, label, note)

    def _calibration_duplicate(
        self,
        batch_id: int,
        session_ref: str,
        item_id: int,
        exclude_id: int | None = None,
    ) -> None:
        for row in self.db.execute(
            "SELECT id, session_ref FROM calibration_entries "
            "WHERE batch_id = ? AND item_id = ? AND withdrawn_at IS NULL",
            (batch_id, item_id),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["session_ref"])
            ) == identity_key(session_ref):
                raise StoreError(
                    f"this task is already recorded in session "
                    f"{session_ref!r}; nothing was saved"
                )

    def add_calibration_entry(
        self,
        batch_id: int,
        session_ref: str,
        session_date: str,
        facilitator: str,
        item_id: int,
        outcome: str,
        agreed_label: str | None,
        note: str,
        actor: str,
    ) -> int:
        self._calibration_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        values = self._calibration_fields(
            batch_id,
            session_ref,
            session_date,
            facilitator,
            item_id,
            outcome,
            agreed_label,
            note,
        )
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("recorded by is blank; nothing was saved")
        self._calibration_duplicate(batch_id, values[0], values[3])
        cur = self.db.execute(
            "INSERT INTO calibration_entries (batch_id, session_ref, "
            "session_date, facilitator, item_id, outcome, agreed_label, "
            "note, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _calibration_row(self, batch_id: int, entry_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM calibration_entries WHERE id = ? AND batch_id = ?",
            "calibration entry",
            entry_id=entry_id,
            batch_id=batch_id,
        )

    def correct_calibration_entry(
        self,
        batch_id: int,
        entry_id: int,
        session_ref: str,
        session_date: str,
        facilitator: str,
        item_id: int,
        outcome: str,
        agreed_label: str | None,
        note: str,
        reason: str,
        actor: str,
    ) -> None:
        self._calibration_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._calibration_row(batch_id, entry_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this calibration entry is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._calibration_fields(
            batch_id,
            session_ref,
            session_date,
            facilitator,
            item_id,
            outcome,
            agreed_label,
            note,
        )
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError(
                "a correction needs a reason and who made it; nothing was changed"
            )
        self._calibration_duplicate(batch_id, values[0], values[3], exclude_id=entry_id)
        old = " / ".join(
            str(row[k] or "") for k in ("session_ref", "item_id", "outcome")
        )
        new = " / ".join((values[0], str(values[3]), values[4]))
        self.db.execute(
            "UPDATE calibration_entries SET session_ref = ?, "
            "session_date = ?, facilitator = ?, item_id = ?, "
            "outcome = ?, agreed_label = ?, note = ? WHERE id = ?",
            (*values, entry_id),
        )
        self.db.execute(
            "INSERT INTO calibration_history (entry_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (entry_id, old, new, reason, actor, now_iso()),
        )
        self.db.commit()

    def _calibration_withdraw(
        self, batch_id: int, entry_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._calibration_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._calibration_row(batch_id, entry_id)
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError("this needs a reason and who did it; nothing was changed")
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this calibration entry is already withdrawn; nothing was changed"
            )
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError(
                    "this calibration entry is not withdrawn; nothing was changed"
                )
            self._calibration_duplicate(
                batch_id,
                str(row["session_ref"]),
                int(row["item_id"]),
                exclude_id=entry_id,
            )
        if withdraw:
            self.db.execute(
                "UPDATE calibration_entries SET withdrawn_at = ?, "
                "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
                (now_iso(), actor, reason, entry_id),
            )
        else:
            self.db.execute(
                "UPDATE calibration_entries SET withdrawn_at = NULL, "
                "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
                (entry_id,),
            )
        self.db.execute(
            "INSERT INTO calibration_history (entry_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                entry_id,
                "withdrawn" if not withdraw else "standing",
                "withdrawn" if withdraw else "standing",
                reason,
                actor,
                now_iso(),
            ),
        )
        self.db.commit()

    def withdraw_calibration_entry(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._calibration_withdraw(batch_id, entry_id, reason, actor, True)

    def restore_calibration_entry(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._calibration_withdraw(batch_id, entry_id, reason, actor, False)

    def calibration(self, batch_id: int) -> CalibrationReport:
        self._calibration_batch(batch_id)
        rows: list[CalibrationRow] = []
        for r in self.db.execute(
            "SELECT c.*, i.external_id FROM calibration_entries c "
            "JOIN items i ON i.id = c.item_id "
            "WHERE c.batch_id = ? ORDER BY c.id",
            (batch_id,),
        ):
            rows.append(
                {
                    "id": int(r["id"]),
                    "session_ref": str(r["session_ref"]),
                    "session_date": str(r["session_date"]),
                    "facilitator": str(r["facilitator"]),
                    "item_id": int(r["item_id"]),
                    "external_id": str(r["external_id"]),
                    "outcome": str(r["outcome"]),
                    "agreed_label": r["agreed_label"],
                    "note": str(r["note"]),
                    "withdrawn": r["withdrawn_at"] is not None,
                }
            )
        batch_tasks = int(
            self.db.execute(
                "SELECT COUNT(*) FROM items WHERE batch_id = ?", (batch_id,)
            ).fetchone()[0]
        )
        return calibration_report(rows, batch_tasks)

    def calibration_csv(self, batch_id: int) -> str:
        return calibration_csv(self.calibration(batch_id))

    def list_calibration_decision_events3957(
        self,
    ) -> list[CalibrationDecisionRow3957]:
        """Every calibration correction/withdrawal/restore decision
        across all batches, newest first, as recorded."""
        rows: list[CalibrationDecisionRow3957] = []
        for r in self.db.execute(
            "SELECT h.old_value, h.new_value, h.reason, h.actor, "
            "h.created_at, b.name AS batch_name, c.session_ref, "
            "i.external_id FROM calibration_history h "
            "JOIN calibration_entries c ON c.id = h.entry_id "
            "JOIN batches b ON b.id = c.batch_id "
            "JOIN items i ON i.id = c.item_id "
            "ORDER BY h.id DESC"
        ):
            old_value = str(r["old_value"])
            new_value = str(r["new_value"])
            action = history_action(old_value, new_value)
            rows.append(
                {
                    "action": action,
                    "batch_name": str(r["batch_name"]),
                    "session_ref": str(r["session_ref"]),
                    "external_id": str(r["external_id"]),
                    "old_value": old_value,
                    "new_value": new_value,
                    "reason": str(r["reason"]),
                    "actor": str(r["actor"]),
                    "created_at": str(r["created_at"]),
                }
            )
        return rows
