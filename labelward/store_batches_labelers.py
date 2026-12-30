"""Labeler roster methods split from store_batches.py; behavior unchanged."""

import sqlite3
from typing import TypedDict

from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    check_text_length,
    entry_date,
    identity_key,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract


class LabelerRow(TypedDict):
    """One labelers table row, as the roster methods return it."""

    id: int
    name: str
    created_at: str
    status: str
    left_at: str | None
    left_reason: str | None
    left_by: str | None
    joined_date: str | None
    left_date: str | None


def _labeler_row(row: sqlite3.Row) -> LabelerRow:
    return {
        "id": int(row["id"]),
        "name": str(row["name"]),
        "created_at": str(row["created_at"]),
        "status": str(row["status"]),
        "left_at": str(row["left_at"]) if row["left_at"] is not None else None,
        "left_reason": (
            str(row["left_reason"]) if row["left_reason"] is not None else None
        ),
        "left_by": str(row["left_by"]) if row["left_by"] is not None else None,
        "joined_date": (
            str(row["joined_date"]) if row["joined_date"] is not None else None
        ),
        "left_date": str(row["left_date"]) if row["left_date"] is not None else None,
    }


class StoreBatchesLabelersMixin(StoreContract):
    # ------------------------------------------------------------- labelers

    def add_labeler(
        self, name: str, joined_date: str | None = None
    ) -> tuple[LabelerRow, bool]:
        check_no_control_chars(name, "labeler name")
        name = canonical_name(name)
        if not name:
            raise StoreError("labeler name is required")
        check_name_length(name, "labeler name")
        for row in self.db.execute("SELECT * FROM labelers"):
            if identity_key(row["name"]) == identity_key(name):
                return _labeler_row(row), False
        joined = recorded_date(joined_date, "joined date")
        # No joined date written stays unknown (NULL): inventing
        # the registration day would hide the labeler from every
        # statement period before today.
        cur = self.db.execute(
            "INSERT INTO labelers (name, created_at, joined_date) VALUES (?, ?, ?)",
            (name, now_iso(), joined),
        )
        self.db.commit()
        created = self.get_labeler(int(cur.lastrowid or 0))
        if created is None:
            raise StoreError("labeler was not recorded; nothing was changed")
        return created, True

    def get_labeler(self, labeler_id: int) -> LabelerRow | None:
        row = self.db.execute(
            "SELECT * FROM labelers WHERE id = ?", (labeler_id,)
        ).fetchone()
        return _labeler_row(row) if row else None

    def list_labelers(self) -> list[LabelerRow]:
        return [
            _labeler_row(r)
            for r in self.db.execute("SELECT * FROM labelers ORDER BY name")
        ]

    def correct_joined_date(
        self, labeler_id: int, joined_date: str | None
    ) -> LabelerRow:
        """Correct a typo'd joined date from the roster screen.

        Blank is refused, never filled in by the program, and an
        impossible date is refused by recorded_date; either way
        nothing changes. A corrected date after the recorded left
        date is refused naming both, mirroring mark_labeler_left.
        """
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            raise StoreError("labeler not found")
        if not (joined_date or "").strip():
            raise StoreError(
                "joined date is required to correct it; "
                "write the real joined date as YYYY-MM-DD; "
                "nothing was changed"
            )
        joined = recorded_date(joined_date, "joined date")
        # No joined date written stays unknown (NULL): inventing
        # the registration day would hide the labeler from every
        # statement period before today.
        left = labeler.get("left_date")
        if joined and left and joined > left:
            raise StoreError(
                f"joined date {joined} is after left date {left} "
                f"for {labeler['name']}; correct one of the dates; "
                "nothing was changed"
            )
        with self.db:
            self.db.execute(
                "UPDATE labelers SET joined_date = ? WHERE id = ?",
                (joined, labeler_id),
            )
        corrected = self.get_labeler(labeler_id)
        if corrected is None:
            raise StoreError("labeler was not recorded; nothing was changed")
        return corrected

    def correct_left_date(self, labeler_id: int, left_date: str | None) -> LabelerRow:
        """Correct a typo'd left date from the roster screen.

        Mirrors correct_joined_date: blank is refused, never
        filled in by the program, and an impossible date is
        refused by recorded_date; either way nothing changes. A
        corrected date before the recorded joined date is refused
        naming both, mirroring mark_labeler_left. Only a labeler
        recorded as left has a left date to correct; the standing,
        reason, and recorder stay as recorded.
        """
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            raise StoreError("labeler not found")
        if labeler.get("status") != "left":
            raise StoreError(
                f"{labeler['name']} is not recorded as left; "
                "there is no left date to correct; nothing was changed"
            )
        if not (left_date or "").strip():
            raise StoreError(
                "left date is required to correct it; "
                "write the real left date as YYYY-MM-DD; "
                "nothing was changed"
            )
        left = recorded_date(left_date, "left date")
        joined = labeler.get("joined_date")
        if left and joined and left < joined:
            raise StoreError(
                f"left date {left} is before joined date {joined} "
                f"for {labeler['name']}; correct one of the dates; "
                "nothing was changed"
            )
        with self.db:
            self.db.execute(
                "UPDATE labelers SET left_date = ? WHERE id = ?",
                (left, labeler_id),
            )
        corrected = self.get_labeler(labeler_id)
        if corrected is None:
            raise StoreError("labeler was not recorded; nothing was changed")
        return corrected

    def _labeler_id(self, name: str) -> int:
        labeler, _ = self.add_labeler(name)
        return labeler["id"]

    def mark_labeler_left(
        self,
        labeler_id: int,
        reason: str | None,
        recorded_by: str | None,
        left_date: str | None = None,
    ) -> LabelerRow | None:
        """Record that a labeler left the team.

        Owner: the QA lead. Their name, answers, and finals stay in
        every report; they simply receive no new assignments.
        Reactivating is the undo for a mistaken record.
        """
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            raise StoreError("labeler not found")
        check_no_control_chars(reason or "", "labeler left reason", allow_newlines=True)
        check_no_control_chars(recorded_by or "", "who recorded the leaving")
        reason = (reason or "").strip()
        recorded_by = (recorded_by or "").strip()
        if not reason:
            raise StoreError(
                "write why this labeler is recorded as having left; nothing was changed"
            )
        if not recorded_by:
            raise StoreError("write who recorded the leaving")
        check_text_length(reason, "labeler left reason")
        check_name_length(recorded_by, "who recorded the leaving")
        left = recorded_date(left_date, "left date")
        joined = labeler.get("joined_date")
        if left and joined and left < joined:
            raise StoreError(
                f"left date {left} is before joined date {joined} "
                f"for {labeler['name']}; correct one of the dates; "
                "nothing was changed"
            )
        if labeler.get("status") == "left":
            raise StoreError(
                f"{labeler['name']} is already recorded as left "
                f"({labeler['left_at']}: {labeler['left_reason']})"
            )
        with self.db:
            self.db.execute(
                "UPDATE labelers SET status = 'left', left_at = ?, "
                "left_date = ?, left_reason = ?, left_by = ? "
                "WHERE id = ?",
                (now_iso(), left or entry_date(), reason, recorded_by, labeler_id),
            )
            self._event(
                None,
                None,
                "labeler_left",
                recorded_by,
                f"{labeler['name']} left: {reason}; answers and "
                "finals stay, no new assignments",
            )
        return self.get_labeler(labeler_id)

    def reactivate_labeler(
        self, labeler_id: int, reason: str | None, recorded_by: str | None
    ) -> LabelerRow | None:
        """Undo a leaving record (mistake, or the labeler returned)."""
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            raise StoreError("labeler not found")
        check_no_control_chars(
            reason or "", "labeler return reason", allow_newlines=True
        )
        check_no_control_chars(recorded_by or "", "who recorded the return")
        reason = (reason or "").strip()
        recorded_by = (recorded_by or "").strip()
        if not reason:
            raise StoreError(
                "write why this labeler is active again; nothing was changed"
            )
        if not recorded_by:
            raise StoreError("write who recorded the return")
        check_text_length(reason, "labeler return reason")
        check_name_length(recorded_by, "who recorded the return")
        if labeler.get("status") != "left":
            raise StoreError(f"{labeler['name']} is not recorded as left")
        with self.db:
            self.db.execute(
                "UPDATE labelers SET status = 'active', left_at = NULL, "
                "left_date = NULL, left_reason = NULL, left_by = NULL "
                "WHERE id = ?",
                (labeler_id,),
            )
            self._event(
                None,
                None,
                "labeler_reactivated",
                recorded_by,
                f"{labeler['name']} active again: {reason} "
                f"(was left {labeler['left_at']}: "
                f"{labeler['left_reason']})",
            )
        return self.get_labeler(labeler_id)

    def list_labeler_status_events(self) -> list[EventRow]:
        """Every departure/reactivation decision, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('labeler_left', 'labeler_reactivated') "
                "ORDER BY id DESC"
            )
        ]
