"""Review turnaround entries against their targets."""

import sqlite3
from typing import TYPE_CHECKING

from .store_common import (
    StoreError,
    actual_date,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
    recorded_date,
    refuse_left_work,
    set_withdrawn,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row

EntryValues = tuple[str, str, str, str | None, str, str | None]


class StoreReviewSlaEntriesMixin(StoreContract):
    if TYPE_CHECKING:

        def _sla_batch(self, batch_id: int, write: bool = False) -> None: ...

        @staticmethod
        def _sla_actor(actor: str) -> str: ...

        @staticmethod
        def _sla_reason(reason: str) -> str: ...

        def _sla_history(
            self,
            target_id: int | None,
            entry_id: int | None,
            old: str,
            new: str,
            reason: str,
            actor: str,
        ) -> None: ...

    def _refuse_left_packet_reviewer(
        self, reviewer: str, state: str, reviewed_date: str | None
    ) -> None:
        """New review work cannot wait on a reviewer who left.

        A pending packet naming a registered labeler recorded as
        left would wait on someone who no longer works here, and a
        review dated after she left cannot have happened. One dated
        on or before the left date is history and still records, and
        an unregistered reviewer is not refused.
        """
        refuse_left_work(
            self.db,
            reviewer,
            state,
            reviewed_date,
            "new review work",
            "a review",
        )

    def _entry_fields(
        self,
        reference: str,
        ready_date: str,
        state: str,
        reviewer: str,
        reviewed_date: str | None,
        note: str | None,
    ) -> EntryValues:
        for value, what in (
            (reference, "packet reference"),
            (reviewer, "reviewer"),
            (note or "", "packet note"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        reference = canonical_name(reference)
        reviewer = canonical_name(reviewer)
        if not reference:
            raise StoreError("packet reference is blank; nothing was saved")
        if not reviewer:
            raise StoreError("reviewer is blank; nothing was saved")
        if state not in ("pending", "reviewed"):
            raise StoreError(
                f"packet state {state!r} is not pending or "
                "reviewed; choose one, nothing was saved"
            )
        ready = recorded_date(ready_date, "ready date")
        if ready is None:
            raise StoreError("ready date is blank; nothing was saved")
        # A review already happened, so its date cannot be tomorrow;
        # the ready date of a pending packet is the plan and stays free.
        reviewed = (
            actual_date(reviewed_date, "reviewed date") if reviewed_date else None
        )
        if state == "reviewed" and reviewed is None:
            raise StoreError(
                "a reviewed packet needs the date it was reviewed; nothing was saved"
            )
        if state == "pending" and reviewed is not None:
            raise StoreError(
                "a pending packet cannot carry a reviewed date; nothing was saved"
            )
        if reviewed is not None and reviewed < ready:
            raise StoreError(
                "a packet cannot be reviewed before its ready date; nothing was saved"
            )
        self._refuse_left_packet_reviewer(reviewer, state, reviewed)
        return (
            reference,
            ready,
            state,
            reviewed,
            reviewer,
            canonical_name(note or "") or None,
        )

    def _entry_duplicate(
        self, batch_id: int, reference: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id, reference FROM review_sla_entries "
            "WHERE batch_id = ? AND withdrawn_at IS NULL",
            (batch_id,),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["reference"])
            ) == identity_key(reference):
                raise StoreError(
                    f"packet {reference!r} is already recorded "
                    "for this batch; nothing was saved"
                )

    def add_review_sla_entry(
        self,
        batch_id: int,
        reference: str,
        ready_date: str,
        state: str,
        reviewer: str,
        actor: str,
        reviewed_date: str | None = None,
        note: str | None = None,
    ) -> int:
        self._sla_batch(batch_id, write=True)
        values = self._entry_fields(
            reference, ready_date, state, reviewer, reviewed_date, note
        )
        actor = self._sla_actor(actor)
        self._entry_duplicate(batch_id, values[0])
        cur = self.db.execute(
            "INSERT INTO review_sla_entries (batch_id, reference, "
            "ready_date, state, reviewed_date, reviewer, note, "
            "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _entry_row(self, batch_id: int, entry_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM review_sla_entries WHERE id = ? AND batch_id = ?",
            "review packet",
            entry_id=entry_id,
            batch_id=batch_id,
        )

    def correct_review_sla_entry(
        self,
        batch_id: int,
        entry_id: int,
        reference: str,
        ready_date: str,
        state: str,
        reviewer: str,
        reason: str,
        actor: str,
        reviewed_date: str | None = None,
        note: str | None = None,
    ) -> None:
        self._sla_batch(batch_id, write=True)
        row = self._entry_row(batch_id, entry_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this review packet is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        values = self._entry_fields(
            reference, ready_date, state, reviewer, reviewed_date, note
        )
        reason = self._sla_reason(reason)
        actor = self._sla_actor(actor)
        self._entry_duplicate(batch_id, values[0], exclude_id=entry_id)
        old = f"{row['reference']} / {row['state']}"
        new = f"{values[0]} / {values[2]}"
        self.db.execute(
            "UPDATE review_sla_entries SET reference = ?, ready_date = ?, "
            "state = ?, reviewed_date = ?, reviewer = ?, note = ? "
            "WHERE id = ?",
            (*values, entry_id),
        )
        self._sla_history(None, entry_id, old, new, reason, actor)
        self.db.commit()

    def _entry_withdraw(
        self, batch_id: int, entry_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._sla_batch(batch_id, write=True)
        row = self._entry_row(batch_id, entry_id)
        reason = self._sla_reason(reason)
        actor = self._sla_actor(actor)
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this review packet is already withdrawn; nothing was changed"
            )
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError(
                    "this review packet is not withdrawn; nothing was changed"
                )
            self._entry_duplicate(batch_id, str(row["reference"]), exclude_id=entry_id)
            self._refuse_left_packet_reviewer(
                str(row["reviewer"]),
                str(row["state"]),
                str(row["reviewed_date"]) if row["reviewed_date"] else None,
            )
        set_withdrawn(
            self.db,
            "review_sla_entries",
            entry_id,
            withdraw=withdraw,
            reason=reason,
            actor=actor,
        )
        self._sla_history(
            None,
            entry_id,
            "withdrawn" if not withdraw else "standing",
            "withdrawn" if withdraw else "standing",
            reason,
            actor,
        )
        self.db.commit()

    def withdraw_review_sla_entry(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._entry_withdraw(batch_id, entry_id, reason, actor, True)

    def restore_review_sla_entry(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._entry_withdraw(batch_id, entry_id, reason, actor, False)
