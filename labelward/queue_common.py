"""The queue shape the rework and span review queues share.

Both queues assign a task to a named person with the assigned date
and what to do; no deadline is invented. Each entry is open or
done; done carries the date, who did it, and a note. The words in
every refusal are the queue's own, passed in by its module.
"""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from .queue_counts import (
    QUEUE_CSV_TAIL_HEADER,
    QueueRowBase,
    queue_csv_tail,
    queue_percent_done,
    queue_report_counts,
    queue_standing_open,
)
from .store_common import (
    StoreError,
    actual_date,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row

__all__ = [
    "QUEUE_CSV_TAIL_HEADER",
    "QueueEntryFields",
    "QueueKind",
    "QueueStoreMixin",
    "QueueRowBase",
    "QueueValues",
    "checked_queue_fields",
    "history_action",
    "queue_add",
    "queue_correct",
    "queue_csv_tail",
    "queue_decision_events",
    "queue_duplicate",
    "queue_history",
    "queue_insert",
    "queue_percent_done",
    "queue_report_counts",
    "queue_rows",
    "queue_standing_open",
    "queue_update",
    "queue_withdraw",
]


@dataclass(frozen=True)
class QueueEntryFields:
    """One queue entry as entered, before it is checked."""

    item_id: int
    person: str
    assigned_date: str
    note: str
    state: str
    done_date: str | None
    done_by: str | None
    done_note: str | None


QueueValues = tuple[int, str, str, str, str, str | None, str | None, str | None]


def checked_queue_fields(
    fields: QueueEntryFields,
    noun: str,
    person_label: str,
    candidate_ids: set[int],
    candidate_error: str,
) -> QueueValues:
    """The entry checked and canonicalized, or refused in the
    queue's own words with nothing saved."""
    for value, what in (
        (fields.person, person_label),
        (fields.note, f"{noun} note"),
        (fields.done_by or "", f"{noun} done by"),
        (fields.done_note or "", f"{noun} done note"),
    ):
        check_no_control_chars(value, what)
        check_text_length(value, what, 500)
    if fields.item_id not in candidate_ids:
        raise StoreError(candidate_error)
    person = canonical_name(fields.person)
    note = canonical_name(fields.note)
    if not person:
        raise StoreError(f"{person_label} is blank; nothing was saved")
    if not note:
        raise StoreError(f"{noun} note is blank; nothing was saved")
    assigned = recorded_date(fields.assigned_date, f"{noun} assigned date")
    if assigned is None:
        raise StoreError(f"{noun} assigned date is blank; nothing was saved")
    if fields.state not in ("open", "done"):
        raise StoreError(
            f"{noun} state {fields.state!r} is not open or done; "
            "choose one, nothing was saved"
        )
    # Done already happened, so tomorrow is refused by name;
    # the assigned date above may be planned ahead.
    done_on = (
        actual_date(fields.done_date, f"{noun} done date") if fields.done_date else None
    )
    by = canonical_name(fields.done_by or "") or None
    done_text = canonical_name(fields.done_note or "") or None
    if fields.state == "done" and (done_on is None or by is None or not done_text):
        raise StoreError(
            f"done {noun} needs the done date, who did it, and "
            "a done note; nothing was saved"
        )
    if fields.state == "open" and (
        done_on is not None or by is not None or done_text is not None
    ):
        raise StoreError(
            f"open {noun} cannot carry a done date, done-by, or "
            "done note; nothing was saved"
        )
    if done_on is not None and done_on < assigned:
        raise StoreError(
            f"{noun} cannot be done before it was assigned; nothing was saved"
        )
    return (
        fields.item_id,
        person,
        assigned,
        note,
        fields.state,
        done_on,
        by,
        done_text,
    )


def queue_duplicate(
    db: sqlite3.Connection,
    table: str,
    person_column: str,
    batch_id: int,
    item_id: int,
    person: str,
    queue_name: str,
    exclude_id: int | None = None,
) -> None:
    """Refuse a second standing entry for the same task and
    person, however the name is spelled."""
    for row in db.execute(
        f"SELECT id, {person_column} FROM {table} "
        "WHERE batch_id = ? AND item_id = ? AND withdrawn_at IS NULL",
        (batch_id, item_id),
    ):
        if int(row["id"]) != exclude_id and identity_key(
            str(row[person_column])
        ) == identity_key(person):
            raise StoreError(
                f"this task is already in the {queue_name} queue "
                f"for {person!r}; nothing was saved"
            )


def queue_insert(
    db: sqlite3.Connection,
    table: str,
    person_column: str,
    batch_id: int,
    values: QueueValues,
    actor: str,
) -> int:
    """Record the checked entry and answer its id."""
    cur = db.execute(
        f"INSERT INTO {table} (batch_id, item_id, "
        f"{person_column}, assigned_date, note, state, done_date, "
        "done_by, done_note, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (batch_id, *values, actor, now_iso()),
    )
    db.commit()
    return int(cur.lastrowid or 0)


def queue_update(
    db: sqlite3.Connection,
    table: str,
    person_column: str,
    values: QueueValues,
    entry_id: int,
) -> None:
    """Write the checked correction over the entry."""
    db.execute(
        f"UPDATE {table} SET item_id = ?, {person_column} = ?, "
        "assigned_date = ?, note = ?, state = ?, done_date = ?, "
        "done_by = ?, done_note = ? WHERE id = ?",
        (*values, entry_id),
    )


def queue_history(
    db: sqlite3.Connection,
    history_table: str,
    entry_id: int,
    old_value: str,
    new_value: str,
    reason: str,
    actor: str,
) -> None:
    """Record what changed, why, and who changed it."""
    db.execute(
        f"INSERT INTO {history_table} (entry_id, old_value, "
        "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (entry_id, old_value, new_value, reason, actor, now_iso()),
    )


def history_action(old_value: str, new_value: str) -> str:
    """What a history row did: a standing entry withdrawn, a
    withdrawn entry restored, anything else corrected."""
    if old_value == "standing" and new_value == "withdrawn":
        return "withdrawn"
    if old_value == "withdrawn" and new_value == "standing":
        return "restored"
    return "corrected"


@dataclass(frozen=True)
class QueueKind:
    """One queue's own words and tables, from literal instances in
    the store modules only. kind_word "rework" is not "rework
    queue" in the duplicate refusal -- bytes matter."""

    items_table: str
    history_table: str
    person_column: str
    kind_word: str
    entry_label: str
    person_label: str
    eligibility_message: str
    subject_key: str
    extra_key: str


CandidateIds = Callable[[], set[int]]


def _checked(
    kind: QueueKind, fields: QueueEntryFields, ids: CandidateIds
) -> QueueValues:
    return checked_queue_fields(
        fields, kind.kind_word, kind.person_label, ids(), kind.eligibility_message
    )


def _duplicate(
    db: sqlite3.Connection,
    kind: QueueKind,
    batch_id: int,
    item_id: int,
    person: str,
    exclude_id: int | None = None,
) -> None:
    queue_duplicate(
        db,
        kind.items_table,
        kind.person_column,
        batch_id,
        item_id,
        person,
        kind.kind_word,
        exclude_id,
    )


def _refuse_left_person(db: sqlite3.Connection, kind: QueueKind, person: str) -> None:
    """New queue work for a labeler recorded as left is refused by
    name, mirroring new assignments; a person who is not a
    registered labeler (an outside reviewer) is not refused."""
    for row in db.execute(
        "SELECT name, status, left_date, left_at, left_reason FROM labelers"
    ):
        if identity_key(str(row["name"])) == identity_key(person) and (
            row["status"] == "left"
        ):
            raise StoreError(
                f"{row['name']} left the team "
                f"({row['left_date'] or row['left_at']}: {row['left_reason']}) "
                f"and takes no new {kind.kind_word} work; reactivate "
                "the labeler first if that record is wrong; "
                "nothing was saved"
            )


def queue_add(
    db: sqlite3.Connection,
    kind: QueueKind,
    batch_id: int,
    fields: QueueEntryFields,
    actor: str,
    candidate_ids: CandidateIds,
) -> int:
    """Fields, recorded-by, duplicate, insert -- refusal order kept."""
    values = _checked(kind, fields, candidate_ids)
    actor = canonical_name(actor)
    if not actor:
        raise StoreError("recorded by is blank; nothing was saved")
    _refuse_left_person(db, kind, values[1])
    _duplicate(db, kind, batch_id, values[0], values[1])
    return queue_insert(
        db, kind.items_table, kind.person_column, batch_id, values, actor
    )


def queue_correct(
    db: sqlite3.Connection,
    kind: QueueKind,
    batch_id: int,
    entry_id: int,
    row: sqlite3.Row,
    fields: QueueEntryFields,
    reason: str,
    actor: str,
    candidate_ids: CandidateIds,
) -> None:
    """Withdrawn, fields, reason/actor, duplicate, update, history."""
    if row["withdrawn_at"] is not None:
        raise StoreError(
            f"this {kind.entry_label} is withdrawn; restore it "
            "before correcting; nothing was changed"
        )
    values = _checked(kind, fields, candidate_ids)
    reason, actor = canonical_name(reason), canonical_name(actor)
    if not reason or not actor:
        raise StoreError(
            "a correction needs a reason and who made it; nothing was changed"
        )
    if identity_key(str(row[kind.person_column])) != identity_key(values[1]):
        _refuse_left_person(db, kind, values[1])
    _duplicate(db, kind, batch_id, values[0], values[1], exclude_id=entry_id)
    old = " / ".join(
        str(row[k] or "") for k in ("item_id", kind.person_column, "state")
    )
    new = " / ".join((str(values[0]), values[1], values[4]))
    queue_update(db, kind.items_table, kind.person_column, values, entry_id)
    queue_history(db, kind.history_table, entry_id, old, new, reason, actor)
    db.commit()


def queue_withdraw(
    db: sqlite3.Connection,
    kind: QueueKind,
    batch_id: int,
    entry_id: int,
    row: sqlite3.Row,
    reason: str,
    actor: str,
    withdraw: bool,
) -> None:
    """Reason/actor first; restoring re-checks the duplicate and,
    for an open entry, that its person has not since left -- a
    done entry is history and restores as before."""
    reason, actor = canonical_name(reason), canonical_name(actor)
    if not reason or not actor:
        raise StoreError("this needs a reason and who did it; nothing was changed")
    if withdraw and row["withdrawn_at"] is not None:
        raise StoreError(
            f"this {kind.entry_label} is already withdrawn; nothing was changed"
        )
    if not withdraw:
        if row["withdrawn_at"] is None:
            raise StoreError(
                f"this {kind.entry_label} is not withdrawn; nothing was changed"
            )
        if row["state"] == "open":
            _refuse_left_person(db, kind, str(row[kind.person_column]))
        _duplicate(
            db,
            kind,
            batch_id,
            int(row["item_id"]),
            str(row[kind.person_column]),
            exclude_id=entry_id,
        )
    if withdraw:
        db.execute(
            f"UPDATE {kind.items_table} SET withdrawn_at = ?, "
            "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
            (now_iso(), actor, reason, entry_id),
        )
    else:
        db.execute(
            f"UPDATE {kind.items_table} SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (entry_id,),
        )
    queue_history(
        db,
        kind.history_table,
        entry_id,
        "withdrawn" if not withdraw else "standing",
        "withdrawn" if withdraw else "standing",
        reason,
        actor,
    )
    db.commit()


def queue_rows(
    db: sqlite3.Connection,
    kind: QueueKind,
    batch_id: int,
    extra_by_item: dict[int, str],
) -> list[dict[str, object]]:
    """Every entry, extra value "" when its candidate is gone."""
    return [
        {
            "id": int(r["id"]),
            "item_id": int(r["item_id"]),
            "external_id": str(r["external_id"]),
            kind.extra_key: extra_by_item.get(int(r["item_id"]), ""),
            kind.person_column: str(r[kind.person_column]),
            "assigned_date": str(r["assigned_date"]),
            "note": str(r["note"]),
            "state": str(r["state"]),
            "done_date": r["done_date"],
            "done_by": r["done_by"],
            "done_note": r["done_note"],
            "withdrawn": r["withdrawn_at"] is not None,
        }
        for r in db.execute(
            f"SELECT q.*, i.external_id FROM {kind.items_table} q "
            "JOIN items i ON i.id = q.item_id "
            "WHERE q.batch_id = ? ORDER BY q.id",
            (batch_id,),
        )
    ]


def queue_decision_events(
    db: sqlite3.Connection, kind: QueueKind
) -> list[dict[str, str]]:
    """Every recorded decision for the queue, newest first."""
    return [
        {
            "batch_name": str(r["batch_name"]),
            kind.subject_key: str(r[kind.subject_key]),
            kind.person_column: str(r[kind.person_column]),
            "old_value": str(r["old_value"]),
            "new_value": str(r["new_value"]),
            "reason": str(r["reason"]),
            "actor": str(r["actor"]),
            "created_at": str(r["created_at"]),
        }
        for r in db.execute(
            f"SELECT b.name AS batch_name, i.external_id AS {kind.subject_key}, "
            f"q.{kind.person_column}, h.old_value, h.new_value, h.reason, "
            f"h.actor, h.created_at FROM {kind.history_table} h "
            f"JOIN {kind.items_table} q ON q.id = h.entry_id "
            "JOIN batches b ON b.id = q.batch_id "
            "JOIN items i ON i.id = q.item_id ORDER BY h.id DESC"
        )
    ]


class QueueStoreMixin(StoreContract):
    """The store-side queue sequence both queues share.

    Each queue module keeps its own public names, its QueueKind
    words, and its entry-lookup SQL verbatim; the refusal order
    (batch exists, batch not archived, entry in this batch, then
    the checked write) lives here once.
    """

    def _queue_require_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _queue_checked_row(
        self, sql: str, label: str, batch_id: int, entry_id: int
    ) -> sqlite3.Row:
        self._queue_require_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        return batch_row(self.db, sql, label, entry_id=entry_id, batch_id=batch_id)

    def _queue_add(
        self,
        kind: QueueKind,
        batch_id: int,
        entry: QueueEntryFields,
        actor: str,
        candidate_ids: CandidateIds,
    ) -> int:
        self._queue_require_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        return queue_add(self.db, kind, batch_id, entry, actor, candidate_ids)

    def _queue_correct(
        self,
        kind: QueueKind,
        sql: str,
        batch_id: int,
        entry_id: int,
        entry: QueueEntryFields,
        reason: str,
        actor: str,
        candidate_ids: CandidateIds,
    ) -> None:
        row = self._queue_checked_row(sql, kind.entry_label, batch_id, entry_id)
        queue_correct(
            self.db, kind, batch_id, entry_id, row, entry, reason, actor, candidate_ids
        )

    def _queue_withdraw(
        self,
        kind: QueueKind,
        sql: str,
        batch_id: int,
        entry_id: int,
        reason: str,
        actor: str,
        withdraw: bool,
    ) -> None:
        row = self._queue_checked_row(sql, kind.entry_label, batch_id, entry_id)
        queue_withdraw(self.db, kind, batch_id, entry_id, row, reason, actor, withdraw)
