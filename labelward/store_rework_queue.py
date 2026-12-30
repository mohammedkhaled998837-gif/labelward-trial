"""Rework queue storage (rework_queue.py)."""

import sqlite3
from typing import TypedDict, cast

from .queue_common import (
    QueueEntryFields,
    QueueKind,
    queue_add,
    queue_correct_entry,
    queue_decision_events,
    queue_rows,
    queue_withdraw,
)
from .rework_queue import (
    ReworkCandidate,
    ReworkReport,
    ReworkRow,
    rework_csv,
    rework_report,
)
from .store_common import StoreError
from .store_contract import StoreContract
from .store_row_lookup import batch_row

_KIND = QueueKind(
    items_table="rework_queue_items",
    history_table="rework_queue_history",
    person_column="assignee",
    kind_word="rework",
    entry_label="rework queue entry",
    person_label="rework assignee",
    eligibility_message=(
        "only an adjudicated disagreement can enter the "
        "rework queue; this task is not one, nothing was saved"
    ),
    subject_key="item",
    extra_key="final_label",
)


class ReworkDecisionRow(TypedDict):
    batch_name: str
    item: str
    assignee: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


class StoreReworkQueueMixin(StoreContract):
    def _rework_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _rework_candidates(self, batch_id: int) -> list[ReworkCandidate]:
        candidates: list[ReworkCandidate] = []
        for item in self.db.execute(
            "SELECT i.id, i.external_id, a.final_label FROM items i "
            "JOIN adjudications a ON a.item_id = i.id "
            "WHERE i.batch_id = ? ORDER BY i.id",
            (batch_id,),
        ):
            answers = self.db.execute(
                "SELECT l.name, s.label FROM submissions s "
                "JOIN labelers l ON l.id = s.labeler_id "
                "WHERE s.item_id = ? AND s.status = 'active' "
                "AND s.label IS NOT NULL ORDER BY l.name",
                (item["id"],),
            ).fetchall()
            if len({str(r["label"]) for r in answers}) < 2:
                continue
            candidates.append(
                {
                    "item_id": int(item["id"]),
                    "external_id": str(item["external_id"]),
                    "final_label": str(item["final_label"] or ""),
                    "answers": "; ".join(f"{r['name']}: {r['label']}" for r in answers),
                }
            )
        return candidates

    def _rework_candidate_ids(self, batch_id: int) -> set[int]:
        return {c["item_id"] for c in self._rework_candidates(batch_id)}

    def add_rework_queue_item(
        self,
        batch_id: int,
        item_id: int,
        assignee: str,
        assigned_date: str,
        note: str,
        state: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
        done_note: str | None = None,
    ) -> int:
        self._rework_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        entry = QueueEntryFields(
            item_id, assignee, assigned_date, note, state, done_date, done_by, done_note
        )
        return queue_add(
            self.db,
            _KIND,
            batch_id,
            entry,
            actor,
            lambda: self._rework_candidate_ids(batch_id),
        )

    def _rework_row(self, batch_id: int, entry_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM rework_queue_items WHERE id = ? AND batch_id = ?",
            "rework queue entry",
            entry_id=entry_id,
            batch_id=batch_id,
        )

    def correct_rework_queue_item(
        self,
        batch_id: int,
        entry_id: int,
        item_id: int,
        assignee: str,
        assigned_date: str,
        note: str,
        state: str,
        reason: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
        done_note: str | None = None,
    ) -> None:
        self._rework_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._rework_row(batch_id, entry_id)
        queue_correct_entry(
            self.db,
            _KIND,
            batch_id,
            entry_id,
            row,
            item_id,
            assignee,
            assigned_date,
            note,
            state,
            reason,
            actor,
            lambda: self._rework_candidate_ids(batch_id),
            done_date=done_date,
            done_by=done_by,
            done_note=done_note,
        )

    def _rework_withdraw(
        self, batch_id: int, entry_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._rework_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._rework_row(batch_id, entry_id)
        queue_withdraw(self.db, _KIND, batch_id, entry_id, row, reason, actor, withdraw)

    def withdraw_rework_queue_item(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._rework_withdraw(batch_id, entry_id, reason, actor, True)

    def restore_rework_queue_item(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._rework_withdraw(batch_id, entry_id, reason, actor, False)

    def rework_queue(self, batch_id: int) -> ReworkReport:
        self._rework_batch(batch_id)
        candidates = self._rework_candidates(batch_id)
        finals = {c["item_id"]: c["final_label"] for c in candidates}
        rows = cast("list[ReworkRow]", queue_rows(self.db, _KIND, batch_id, finals))
        return rework_report(candidates, rows)

    def rework_queue_csv(self, batch_id: int) -> str:
        return rework_csv(self.rework_queue(batch_id))

    def list_rework_queue_decision_events(self) -> list[ReworkDecisionRow]:
        """Every recorded rework queue decision, newest first."""
        return cast("list[ReworkDecisionRow]", queue_decision_events(self.db, _KIND))
