"""Client feedback storage (client_feedback.py)."""

import sqlite3
from typing import TypedDict

from .client_feedback import (
    SEVERITIES,
    FeedbackReport,
    FeedbackRow,
    feedback_csv,
    feedback_report,
)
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
from .store_withdraw import withdraw_or_restore

Values = tuple[str, str, str, str, str, str | None, str | None, str | None]


class FeedbackDecisionRow(TypedDict):
    batch_name: str
    reference: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


class StoreClientFeedbackMixin(StoreContract):
    def _feedback_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _refuse_left_addresser(self, addressed_by: str, addressed_on: str) -> None:
        """Feedback addressed after its addresser left cannot have happened.

        A registered labeler recorded as left no longer works here,
        so feedback she addressed after the left date is refused
        naming both dates. One addressed on or before she left is
        history and still records, and an unregistered addresser is
        not refused.
        """
        for row in self.db.execute(
            "SELECT name, status, left_date, left_reason FROM labelers"
        ):
            if identity_key(str(row["name"])) != identity_key(addressed_by):
                continue
            left_date = str(row["left_date"] or "")
            if row["status"] == "left" and left_date and addressed_on > left_date:
                raise StoreError(
                    f"{row['name']} is recorded as left on {left_date} "
                    f"({row['left_reason']}), so feedback addressed on "
                    f"{addressed_on} by them cannot have happened; "
                    "nothing was saved"
                )
            return

    def _feedback_fields(
        self,
        reference: str,
        received_date: str,
        summary: str,
        severity: str,
        state: str,
        addressed_date: str | None,
        addressed_by: str | None,
        response: str | None,
    ) -> Values:
        for value, what in (
            (reference, "feedback reference"),
            (summary, "feedback summary"),
            (addressed_by or "", "addressed by"),
            (response or "", "feedback response"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        reference = canonical_name(reference)
        summary = canonical_name(summary)
        if not reference:
            raise StoreError("feedback reference is blank; nothing was saved")
        if not summary:
            raise StoreError("feedback summary is blank; nothing was saved")
        received = actual_date(received_date, "feedback received date")
        if received is None:
            raise StoreError("feedback received date is blank; nothing was saved")
        if severity not in SEVERITIES:
            raise StoreError(
                f"feedback severity {severity!r} is not minor, major, "
                "or blocking; choose one, nothing was saved"
            )
        if state not in ("open", "addressed"):
            raise StoreError(
                f"feedback state {state!r} is not open or addressed; "
                "choose one, nothing was saved"
            )
        addressed_on = (
            actual_date(addressed_date, "addressed date") if addressed_date else None
        )
        by = canonical_name(addressed_by or "") or None
        reply = canonical_name(response or "") or None
        if state == "addressed" and (addressed_on is None or by is None or not reply):
            raise StoreError(
                "addressed feedback needs the addressed date, who "
                "answered, and the response sent; nothing was saved"
            )
        if state == "open" and (
            addressed_on is not None or by is not None or reply is not None
        ):
            raise StoreError(
                "open feedback cannot carry an addressed date, "
                "addressed-by, or response; nothing was saved"
            )
        if addressed_on is not None and addressed_on < received:
            raise StoreError(
                "feedback cannot be addressed before it was received; nothing was saved"
            )
        if addressed_on is not None and by is not None:
            self._refuse_left_addresser(by, addressed_on)
        return (
            reference,
            received,
            summary,
            severity,
            state,
            addressed_on,
            by,
            reply,
        )

    def _feedback_duplicate(
        self, batch_id: int, reference: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id, reference FROM client_feedback_items "
            "WHERE batch_id = ? AND withdrawn_at IS NULL",
            (batch_id,),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["reference"])
            ) == identity_key(reference):
                raise StoreError(
                    f"feedback reference {reference!r} is already "
                    "recorded for this batch; nothing was saved"
                )

    def add_client_feedback(
        self,
        batch_id: int,
        reference: str,
        received_date: str,
        summary: str,
        severity: str,
        state: str,
        actor: str,
        addressed_date: str | None = None,
        addressed_by: str | None = None,
        response: str | None = None,
    ) -> int:
        self._feedback_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        values = self._feedback_fields(
            reference,
            received_date,
            summary,
            severity,
            state,
            addressed_date,
            addressed_by,
            response,
        )
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("recorded by is blank; nothing was saved")
        self._feedback_duplicate(batch_id, values[0])
        cur = self.db.execute(
            "INSERT INTO client_feedback_items (batch_id, reference, "
            "received_date, summary, severity, state, addressed_date, "
            "addressed_by, response, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _feedback_row(self, batch_id: int, item_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM client_feedback_items WHERE id = ? AND batch_id = ?",
            "feedback item",
            entry_id=item_id,
            batch_id=batch_id,
        )

    def correct_client_feedback(
        self,
        batch_id: int,
        item_id: int,
        reference: str,
        received_date: str,
        summary: str,
        severity: str,
        state: str,
        reason: str,
        actor: str,
        addressed_date: str | None = None,
        addressed_by: str | None = None,
        response: str | None = None,
    ) -> None:
        self._feedback_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._feedback_row(batch_id, item_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this feedback item is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._feedback_fields(
            reference,
            received_date,
            summary,
            severity,
            state,
            addressed_date,
            addressed_by,
            response,
        )
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError(
                "a correction needs a reason and who made it; nothing was changed"
            )
        self._feedback_duplicate(batch_id, values[0], exclude_id=item_id)
        old = " / ".join(str(row[k] or "") for k in ("reference", "severity", "state"))
        new = " / ".join((values[0], values[3], values[4]))
        self.db.execute(
            "UPDATE client_feedback_items SET reference = ?, "
            "received_date = ?, summary = ?, severity = ?, state = ?, "
            "addressed_date = ?, addressed_by = ?, response = ? "
            "WHERE id = ?",
            (*values, item_id),
        )
        self.db.execute(
            "INSERT INTO client_feedback_history (item_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (item_id, old, new, reason, actor, now_iso()),
        )
        self.db.commit()

    def _feedback_withdraw(
        self, batch_id: int, item_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._feedback_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._feedback_row(batch_id, item_id)
        withdraw_or_restore(
            self.db,
            items_table="client_feedback_items",
            history_table="client_feedback_history",
            noun="feedback item",
            withdrawn_at=row["withdrawn_at"],
            item_id=item_id,
            withdraw=withdraw,
            reason=reason,
            actor=actor,
            check_duplicate=lambda: self._feedback_duplicate(
                batch_id, str(row["reference"]), exclude_id=item_id
            ),
        )

    def withdraw_client_feedback(
        self, batch_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._feedback_withdraw(batch_id, item_id, reason, actor, True)

    def restore_client_feedback(
        self, batch_id: int, item_id: int, reason: str, actor: str
    ) -> None:
        self._feedback_withdraw(batch_id, item_id, reason, actor, False)

    def client_feedback(self, batch_id: int) -> FeedbackReport:
        self._feedback_batch(batch_id)
        rows: list[FeedbackRow] = [
            {
                "id": int(r["id"]),
                "reference": str(r["reference"]),
                "received_date": str(r["received_date"]),
                "summary": str(r["summary"]),
                "severity": str(r["severity"]),
                "state": str(r["state"]),
                "addressed_date": r["addressed_date"],
                "addressed_by": r["addressed_by"],
                "response": r["response"],
                "withdrawn": r["withdrawn_at"] is not None,
            }
            for r in self.db.execute(
                "SELECT * FROM client_feedback_items WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]
        return feedback_report(rows)

    def client_feedback_csv(self, batch_id: int) -> str:
        return feedback_csv(self.client_feedback(batch_id))

    def list_client_feedback_decision_events(
        self,
    ) -> list[FeedbackDecisionRow]:
        """Every recorded feedback decision, newest first."""
        return [
            {
                "batch_name": str(r["batch_name"]),
                "reference": str(r["reference"]),
                "old_value": str(r["old_value"]),
                "new_value": str(r["new_value"]),
                "reason": str(r["reason"]),
                "actor": str(r["actor"]),
                "created_at": str(r["created_at"]),
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, i.reference, "
                "h.old_value, h.new_value, h.reason, h.actor, "
                "h.created_at FROM client_feedback_history h "
                "JOIN client_feedback_items i ON i.id = h.item_id "
                "JOIN batches b ON b.id = i.batch_id "
                "ORDER BY h.id DESC"
            )
        ]
