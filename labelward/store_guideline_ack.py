"""Guideline-version acknowledgements by assigned labelers."""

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
    set_withdrawn,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row

AckValues = tuple[str, str, str | None, str | None]


class StoreGuidelineAckMixin(StoreContract):
    if TYPE_CHECKING:

        def _guideline_batch(self, batch_id: int) -> None: ...

        def _assigned_labelers(self, batch_id: int) -> list[str]: ...

        @staticmethod
        def _actor(actor: str) -> str: ...

        def _version_row(self, batch_id: int, version_id: int) -> sqlite3.Row: ...

        def _guideline_history(
            self,
            version_id: int,
            ack_id: int | None,
            old: str,
            new: str,
            reason: str,
            actor: str,
        ) -> None: ...

    def _refuse_left_ack(
        self, labeler_name: str, state: str, ack_date: str | None
    ) -> None:
        """New acknowledgement work cannot wait on a labeler who left.

        A pending acknowledgement for a registered labeler recorded
        as left would wait on someone who no longer works here, and
        an acknowledgement dated after she left cannot have
        happened. One dated on or before the left date is history
        and still records.
        """
        for row in self.db.execute(
            "SELECT name, status, left_date, left_reason FROM labelers"
        ):
            if identity_key(str(row["name"])) != identity_key(labeler_name):
                continue
            if row["status"] != "left":
                return
            left_date = str(row["left_date"] or "")
            if state == "pending":
                raise StoreError(
                    f"{row['name']} is recorded as left "
                    f"({left_date}: {row['left_reason']}) and takes no "
                    "new acknowledgement work; reactivate the labeler "
                    "first if that record is wrong; nothing was saved"
                )
            if ack_date is not None and left_date and ack_date > left_date:
                raise StoreError(
                    f"{row['name']} is recorded as left on {left_date} "
                    f"({row['left_reason']}), so an acknowledgement "
                    f"dated {ack_date} cannot have happened; "
                    "nothing was saved"
                )
            return

    def _ack_fields(
        self,
        batch_id: int,
        version_row: sqlite3.Row,
        labeler_name: str,
        state: str,
        ack_date: str | None,
        note: str | None,
    ) -> AckValues:
        for value, what in (
            (labeler_name, "labeler name"),
            (note or "", "acknowledgement note"),
        ):
            check_no_control_chars(value, what)
            check_text_length(value, what, 500)
        name = canonical_name(labeler_name)
        if not name:
            raise StoreError("labeler name is blank; nothing was saved")
        assigned = self._assigned_labelers(batch_id)
        match = next(
            (a for a in assigned if identity_key(a) == identity_key(name)), None
        )
        if match is None:
            raise StoreError(
                f"{name} has no assignment in this batch, so there is "
                "no acknowledgement to record for them here; "
                "nothing was saved"
            )
        if state not in ("pending", "acknowledged"):
            raise StoreError(
                f"acknowledgement state {state!r} is not pending or "
                "acknowledged; choose one, nothing was saved"
            )
        acked_on = actual_date(ack_date, "acknowledged date") if ack_date else None
        if state == "acknowledged" and acked_on is None:
            raise StoreError(
                "an acknowledged guideline version needs the date it "
                "was acknowledged; nothing was saved"
            )
        if state == "pending" and acked_on is not None:
            raise StoreError(
                "a pending acknowledgement cannot carry an "
                "acknowledged date; nothing was saved"
            )
        if acked_on is not None and acked_on < str(version_row["effective_date"]):
            raise StoreError(
                "a guideline version cannot be acknowledged before "
                "its effective date; nothing was saved"
            )
        self._refuse_left_ack(match, state, acked_on)
        return (match, state, acked_on, canonical_name(note or "") or None)

    def _ack_duplicate(
        self, version_id: int, labeler_name: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id, labeler_name FROM guideline_version_acks "
            "WHERE version_id = ? AND withdrawn_at IS NULL",
            (version_id,),
        ):
            if int(row["id"]) != exclude_id and identity_key(
                str(row["labeler_name"])
            ) == identity_key(labeler_name):
                raise StoreError(
                    f"an acknowledgement for {labeler_name} on this "
                    "guideline version is already recorded; "
                    "nothing was saved"
                )

    def add_guideline_ack(
        self,
        batch_id: int,
        version_id: int,
        labeler_name: str,
        state: str,
        actor: str,
        ack_date: str | None = None,
        note: str | None = None,
    ) -> int:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        version_row = self._version_row(batch_id, version_id)
        if version_row["withdrawn_at"] is not None:
            raise StoreError(
                "this guideline version is withdrawn; restore it "
                "before recording acknowledgements; nothing was saved"
            )
        values = self._ack_fields(
            batch_id, version_row, labeler_name, state, ack_date, note
        )
        actor = self._actor(actor)
        self._ack_duplicate(version_id, values[0])
        cur = self.db.execute(
            "INSERT INTO guideline_version_acks (version_id, "
            "labeler_name, state, ack_date, note, created_by, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (version_id, *values, actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _ack_row(self, batch_id: int, ack_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT a.*, v.effective_date AS version_effective_date, "
            "v.withdrawn_at AS version_withdrawn_at "
            "FROM guideline_version_acks a "
            "JOIN guideline_versions v ON v.id = a.version_id "
            "WHERE a.id = ? AND v.batch_id = ?",
            "acknowledgement",
            entry_id=ack_id,
            batch_id=batch_id,
        )

    def correct_guideline_ack(
        self,
        batch_id: int,
        ack_id: int,
        labeler_name: str,
        state: str,
        reason: str,
        actor: str,
        ack_date: str | None = None,
        note: str | None = None,
    ) -> None:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._ack_row(batch_id, ack_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this acknowledgement is withdrawn; restore it "
                "before correcting; nothing was changed"
            )
        if row["version_withdrawn_at"] is not None:
            raise StoreError(
                "this guideline version is withdrawn; restore it "
                "before correcting its acknowledgements; "
                "nothing was changed"
            )
        version_row = self._version_row(batch_id, int(row["version_id"]))
        values = self._ack_fields(
            batch_id, version_row, labeler_name, state, ack_date, note
        )
        reason = canonical_name(reason)
        actor = self._actor(actor)
        if not reason:
            raise StoreError("a correction needs a reason; nothing was changed")
        self._ack_duplicate(int(row["version_id"]), values[0], exclude_id=ack_id)
        old = f"{row['labeler_name']} / {row['state']}"
        new = f"{values[0]} / {values[1]}"
        self.db.execute(
            "UPDATE guideline_version_acks SET labeler_name = ?, "
            "state = ?, ack_date = ?, note = ? WHERE id = ?",
            (*values, ack_id),
        )
        self._guideline_history(int(row["version_id"]), ack_id, old, new, reason, actor)
        self.db.commit()

    def _ack_withdraw(
        self, batch_id: int, ack_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._guideline_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._ack_row(batch_id, ack_id)
        reason = canonical_name(reason)
        actor = self._actor(actor)
        if not reason:
            raise StoreError("this needs a reason; nothing was changed")
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError(
                "this acknowledgement is already withdrawn; nothing was changed"
            )
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError(
                    "this acknowledgement is not withdrawn; nothing was changed"
                )
            if row["version_withdrawn_at"] is not None:
                raise StoreError(
                    "this guideline version is withdrawn; restore it "
                    "before restoring its acknowledgements; "
                    "nothing was changed"
                )
            self._refuse_left_ack(
                str(row["labeler_name"]),
                str(row["state"]),
                str(row["ack_date"]) if row["ack_date"] else None,
            )
            self._ack_duplicate(
                int(row["version_id"]), str(row["labeler_name"]), exclude_id=ack_id
            )
        set_withdrawn(
            self.db,
            "guideline_version_acks",
            ack_id,
            withdraw=withdraw,
            reason=reason,
            actor=actor,
        )
        self._guideline_history(
            int(row["version_id"]),
            ack_id,
            "withdrawn" if not withdraw else "standing",
            "withdrawn" if withdraw else "standing",
            reason,
            actor,
        )
        self.db.commit()

    def withdraw_guideline_ack(
        self, batch_id: int, ack_id: int, reason: str, actor: str
    ) -> None:
        self._ack_withdraw(batch_id, ack_id, reason, actor, True)

    def restore_guideline_ack(
        self, batch_id: int, ack_id: int, reason: str, actor: str
    ) -> None:
        self._ack_withdraw(batch_id, ack_id, reason, actor, False)
