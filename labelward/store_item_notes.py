"""Labeler questions and flags on an item, answered by the leader.

A labeler assigned to an item writes a question or flags the item
(the kind is the labeler's own choice; nothing is preselected) and
the leader answers it from the screen. A note from a labeler not
assigned to that item, an unknown kind, a blank text, or the same
standing note twice is refused by name and nothing is saved. An
answered note can be reopened with a reason; a note can be
withdrawn and restored with a reason, and a withdrawn note refuses
answers until restored. Open/answered counts and the answered
percent come from the standing notes only; no standing notes means
the percent is undefined, never 0. Percent is Decimal. Beside the
answered percent sits the median answer time in hours: the middle
answered-at minus created-at duration over the standing answered
notes (the mean of the two middle values for an even count), after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location (the median is the middle value of the
ordered data). Open, reopened, and withdrawn notes stay outside;
no standing answered note means the median is undefined, never 0,
and no answer-time target is applied.
"""

import datetime
import io
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    _csv_cell,
    canonical_name,
    check_text_length,
    identity_key,
    now_iso,
)
from .store_common import required_name as _required
from .store_contract import StoreContract

NOTE_KINDS = ("question", "flag")


class ItemNoteRow(TypedDict):
    """One labeler question or flag on an item."""

    id: int
    batch_id: int
    batch_name: str
    item_id: int
    external_id: str
    labeler_name: str
    kind: str
    note_text: str
    created_at: str
    answer_text: str | None
    answered_by: str | None
    answered_at: str | None
    reopened_reason: str | None
    withdrawn_at: str | None
    withdrawn_by: str | None
    withdraw_reason: str | None


class ItemNotesReport(TypedDict):
    """Notes with open/answered counts over the standing notes."""

    notes: list[ItemNoteRow]
    open_count: int
    answered_count: int
    answered_percent: str | None
    median_answer_hours: str | None


def _moment(text: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def _median_answer_hours(standing: list[ItemNoteRow]) -> str | None:
    durations = []
    for note in standing:
        if note["answer_text"] and note["answered_at"]:
            delta = _moment(note["answered_at"]) - _moment(note["created_at"])
            durations.append(Fraction(delta.days * 86400 + delta.seconds, 3600))
    durations.sort()
    if not durations:
        return None
    middle = len(durations) // 2
    median = (
        durations[middle]
        if len(durations) % 2
        else (durations[middle - 1] + durations[middle]) / 2
    )
    return exact_decimal_text(median, rounding=ROUND_HALF_UP)


def _required_text(value: str, what: str) -> str:
    text = (value or "").strip()
    if not text:
        raise StoreError(f"{what} is required; nothing was saved")
    check_text_length(text, what)
    return text


class StoreItemNotesMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    def add_item_note(
        self,
        batch_id: int,
        external_id: str,
        labeler_name: str,
        kind: str,
        note_text: str,
    ) -> int:
        batch = self.db.execute(
            "SELECT name FROM batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        ext = _required(external_id, "the item id")
        item = self.db.execute(
            "SELECT id FROM items WHERE batch_id = ? AND external_id = ?",
            (batch_id, ext),
        ).fetchone()
        if item is None:
            raise StoreError(
                f"item {ext!r} is not in batch {batch['name']!r}; nothing was saved"
            )
        who = _required(labeler_name, "who wrote the note")
        labeler = None
        for row in self.db.execute(
            "SELECT id, name, status, left_date, left_at, left_reason FROM labelers"
        ):
            if identity_key(row["name"]) == identity_key(who):
                labeler = row
                break
        if labeler is None:
            raise StoreError(f"labeler {who!r} not found; nothing was saved")
        if labeler["status"] == "left":
            raise StoreError(
                f"{labeler['name']} left the team "
                f"({labeler['left_date'] or labeler['left_at']}: "
                f"{labeler['left_reason']}) and writes no new item "
                "note; nothing was saved. Reactivate them on the "
                "Labelers screen if that record is wrong"
            )
        assigned = self.db.execute(
            "SELECT 1 FROM assignments WHERE item_id = ? AND labeler_id = ?",
            (item["id"], labeler["id"]),
        ).fetchone()
        if assigned is None:
            raise StoreError(
                f"{labeler['name']!r} is not assigned to item {ext!r}; "
                "only an assigned labeler can ask or flag it; "
                "nothing was saved"
            )
        clean_kind = canonical_name(kind or "").casefold()
        if clean_kind not in NOTE_KINDS:
            raise StoreError(
                "choose whether this is a question or a flag; nothing was saved"
            )
        text = _required_text(note_text, "the question or flag")
        for row in self.db.execute(
            "SELECT labeler_name, note_text FROM item_notes "
            "WHERE item_id = ? AND withdrawn_at IS NULL",
            (item["id"],),
        ):
            if identity_key(row["labeler_name"]) == identity_key(
                labeler["name"]
            ) and identity_key(row["note_text"]) == identity_key(text):
                raise StoreError(
                    f"{labeler['name']!r} already wrote this note on "
                    f"item {ext!r}; nothing was saved"
                )
        cursor = self.db.execute(
            "INSERT INTO item_notes (batch_id, item_id, labeler_name, "
            "kind, note_text, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (batch_id, item["id"], labeler["name"], clean_kind, text, now_iso()),
        )
        self.db.commit()
        note_id = int(cursor.lastrowid or 0)
        self._event(batch_id, int(item["id"]), "item_note", labeler["name"], text)
        return note_id

    def _note_row(self, note_id: int) -> sqlite3.Row:
        row: sqlite3.Row | None = self.db.execute(
            "SELECT * FROM item_notes WHERE id = ?", (note_id,)
        ).fetchone()
        if row is None:
            raise StoreError(f"item note {note_id} not found; nothing was saved")
        return row

    def _standing_note(self, note_id: int) -> sqlite3.Row:
        row = self._note_row(note_id)
        if row["withdrawn_at"]:
            raise StoreError(
                "this note is withdrawn; restore it before changing "
                "it; nothing was saved"
            )
        return row

    def answer_item_note(self, note_id: int, answer: str, answered_by: str) -> None:
        row = self._standing_note(note_id)
        self._refuse_archived_batch(int(row["batch_id"]))
        text = _required_text(answer, "the answer")
        who = _required(answered_by, "who answered")
        if row["answer_text"]:
            raise StoreError(
                f"this note was already answered by "
                f"{row['answered_by']!r}; reopen it first if the "
                "answer is wrong; nothing was saved"
            )
        self.db.execute(
            "UPDATE item_notes SET answer_text = ?, answered_by = ?, "
            "answered_at = ?, reopened_reason = NULL WHERE id = ?",
            (text, who, now_iso(), note_id),
        )
        self._event(
            int(row["batch_id"]),
            int(row["item_id"]),
            "item_note_answered",
            who,
            f"{text} (note {note_id})",
        )
        self.db.commit()

    def reopen_item_note(self, note_id: int, reason: str, actor: str) -> None:
        row = self._standing_note(note_id)
        self._refuse_archived_batch(int(row["batch_id"]))
        why = _required_text(reason, "why the note reopens")
        who = _required(actor, "who reopened the note")
        if not row["answer_text"]:
            raise StoreError("this note is still open; nothing was saved")
        self.db.execute(
            "UPDATE item_notes SET answer_text = NULL, answered_by = NULL, "
            "answered_at = NULL, reopened_reason = ? WHERE id = ?",
            (why, note_id),
        )
        self._event(
            int(row["batch_id"]),
            int(row["item_id"]),
            "item_note_reopened",
            who,
            f"{why} (note {note_id})",
        )
        self.db.commit()

    def withdraw_item_note(self, note_id: int, reason: str, actor: str) -> None:
        row = self._standing_note(note_id)
        self._refuse_archived_batch(int(row["batch_id"]))
        why = _required_text(reason, "why the note is withdrawn")
        who = _required(actor, "who withdrew the note")
        self.db.execute(
            "UPDATE item_notes SET withdrawn_at = ?, withdrawn_by = ?, "
            "withdraw_reason = ? WHERE id = ?",
            (now_iso(), who, why, note_id),
        )
        self._event(
            int(row["batch_id"]),
            int(row["item_id"]),
            "item_note_withdrawn",
            who,
            f"{why} (note {note_id})",
        )
        self.db.commit()

    def restore_item_note(self, note_id: int, reason: str, actor: str) -> None:
        row = self._note_row(note_id)
        self._refuse_archived_batch(int(row["batch_id"]))
        why = _required_text(reason, "why the note is restored")
        who = _required(actor, "who restored the note")
        if not row["withdrawn_at"]:
            raise StoreError("this note is standing; nothing was saved")
        for other in self.db.execute(
            "SELECT labeler_name, note_text FROM item_notes "
            "WHERE item_id = ? AND withdrawn_at IS NULL AND id != ?",
            (row["item_id"], note_id),
        ):
            if identity_key(other["labeler_name"]) == identity_key(
                row["labeler_name"]
            ) and identity_key(other["note_text"]) == identity_key(row["note_text"]):
                raise StoreError(
                    "the same standing note already exists on this "
                    "item; nothing was saved"
                )
        self.db.execute(
            "UPDATE item_notes SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (note_id,),
        )
        self._event(
            int(row["batch_id"]),
            int(row["item_id"]),
            "item_note_restored",
            who,
            f"{why} (note {note_id})",
        )
        self.db.commit()

    def list_item_note_decision_events(self) -> list[EventRow]:
        """Every item note written, answered, reopened, withdrawn,
        and restored, newest first; reopening clears the answer
        and restoring clears the withdrawn fields on the row, so
        this register is where the decision stays."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('item_note', 'item_note_answered', "
                "'item_note_reopened', 'item_note_withdrawn', "
                "'item_note_restored') ORDER BY id DESC"
            )
        ]

    def item_notes(self, batch_id: int | None = None) -> ItemNotesReport:
        query = (
            "SELECT n.*, b.name AS batch_name, i.external_id "
            "FROM item_notes n JOIN batches b ON b.id = n.batch_id "
            "JOIN items i ON i.id = n.item_id "
        )
        params: tuple[int, ...] = ()
        if batch_id is not None:
            query += "WHERE n.batch_id = ? "
            params = (batch_id,)
        query += "ORDER BY n.id"
        notes: list[ItemNoteRow] = [
            {
                "id": int(row["id"]),
                "batch_id": int(row["batch_id"]),
                "batch_name": str(row["batch_name"]),
                "item_id": int(row["item_id"]),
                "external_id": str(row["external_id"]),
                "labeler_name": str(row["labeler_name"]),
                "kind": str(row["kind"]),
                "note_text": str(row["note_text"]),
                "created_at": str(row["created_at"]),
                "answer_text": row["answer_text"],
                "answered_by": row["answered_by"],
                "answered_at": row["answered_at"],
                "reopened_reason": row["reopened_reason"],
                "withdrawn_at": row["withdrawn_at"],
                "withdrawn_by": row["withdrawn_by"],
                "withdraw_reason": row["withdraw_reason"],
            }
            for row in self.db.execute(query, params)
        ]
        standing = [note for note in notes if not note["withdrawn_at"]]
        answered = sum(1 for note in standing if note["answer_text"])
        percent = (
            format(
                (Decimal(answered) * 100 / Decimal(len(standing))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                ),
                "f",
            )
            if standing
            else None
        )
        return {
            "notes": notes,
            "open_count": len(standing) - answered,
            "answered_count": answered,
            "answered_percent": percent,
            "median_answer_hours": _median_answer_hours(standing),
        }

    def item_notes_csv(self) -> bytes:
        report = self.item_notes()
        out = io.StringIO()
        writer = csv_writer(out, lineterminator="\n")
        writer.writerow(
            [
                "batch",
                "item",
                "labeler",
                "kind",
                "note",
                "state",
                "answer",
                "answered_by",
                "answered_at",
                "median_answer_hours",
            ]
        )
        for note in report["notes"]:
            if note["withdrawn_at"]:
                state = "withdrawn"
            elif note["answer_text"]:
                state = "answered"
            else:
                state = "open"
            writer.writerow(
                [
                    _csv_cell(note["batch_name"]),
                    _csv_cell(note["external_id"]),
                    _csv_cell(note["labeler_name"]),
                    note["kind"],
                    _csv_cell(note["note_text"]),
                    state,
                    _csv_cell(note["answer_text"] or ""),
                    _csv_cell(note["answered_by"] or ""),
                    note["answered_at"] or "",
                    report["median_answer_hours"] or "",
                ]
            )
        return out.getvalue().encode()
