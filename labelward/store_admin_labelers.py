"""Labeler admin methods split from store_admin.py; behavior unchanged."""

import json
import sqlite3
from typing import TYPE_CHECKING, Literal, TypedDict

from .store_common import (
    StoreError,
    atomic_press,
    check_no_control_chars,
    now_iso,
)
from .store_contract import StoreContract

if TYPE_CHECKING:
    pass


class LabelerMergeRow(TypedDict):
    """One labeler_merges table row, as list_labeler_merges returns it."""

    id: int
    keep_id: int
    merged_id: int
    snapshot_json: str
    merged_by: str | None
    created_at: str
    undone_at: str | None


class LabelerMergeDecisionRow3995(TypedDict):
    """One labelers_merged / labeler_merge_undone event."""

    kind: str
    actor: str | None
    detail: str | None
    created_at: str


class LabelerNameSwapRow(TypedDict):
    """One labeler_names_swapped event, as list_labeler_name_swaps
    returns it."""

    id: int
    actor: str | None
    detail: str | None
    created_at: str


class _MergeSnapshot(TypedDict):
    """The record ids a labeler merge moved, as stored in snapshot_json."""

    assignments: list[int]
    submissions: list[int]
    cancelled: list[int]
    merged_name: str


def _merge_row(row: sqlite3.Row) -> LabelerMergeRow:
    return {
        "id": int(row["id"]),
        "keep_id": int(row["keep_id"]),
        "merged_id": int(row["merged_id"]),
        "snapshot_json": str(row["snapshot_json"]),
        "merged_by": (str(row["merged_by"]) if row["merged_by"] is not None else None),
        "created_at": str(row["created_at"]),
        "undone_at": (str(row["undone_at"]) if row["undone_at"] is not None else None),
    }


def _snapshot(payload: str) -> _MergeSnapshot:
    loaded: object = json.loads(payload)
    if not isinstance(loaded, dict):
        raise StoreError(
            "the stored labeler merge snapshot is not readable; nothing was changed"
        )
    snapshot: _MergeSnapshot = {
        "assignments": [],
        "submissions": [],
        "cancelled": [],
        "merged_name": "",
    }
    keys: tuple[Literal["assignments", "submissions", "cancelled"], ...] = (
        "assignments",
        "submissions",
        "cancelled",
    )
    for key in keys:
        value = loaded.get(key)
        if not isinstance(value, list) or not all(
            isinstance(record_id, int) and not isinstance(record_id, bool)
            for record_id in value
        ):
            raise StoreError(
                "the stored labeler merge snapshot is not readable; nothing was changed"
            )
        snapshot[key] = [int(record_id) for record_id in value]
    merged_name = loaded.get("merged_name")
    if not isinstance(merged_name, str):
        raise StoreError(
            "the stored labeler merge snapshot is not readable; nothing was changed"
        )
    snapshot["merged_name"] = merged_name
    return snapshot


class StoreAdminLabelersMixin(StoreContract):
    def remove_labeler(self, labeler_id: int) -> bool:
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            return False
        row = self.db.execute(
            "SELECT COUNT(*) AS n FROM assignments WHERE labeler_id = ?",
            (labeler_id,),
        ).fetchone()
        work = int(row["n"]) if row else 0
        if work:
            raise StoreError(
                f"{labeler['name']} has {work} assignment(s); a labeler "
                "with work cannot be deleted, only renamed"
            )
        # Wage, training, quiz, and pattern records reference the
        # labeler too; deleting past them would crash on the foreign
        # key or orphan money and history, so refuse by name.
        for table, what in (
            ("wage_entries", "wage entries"),
            ("training_sessions", "training sessions"),
            ("quiz_attempts", "quiz attempts"),
            ("pattern_causes", "pattern causes"),
            ("submissions", "submissions"),
        ):
            row = self.db.execute(
                f"SELECT COUNT(*) AS n FROM {table} WHERE labeler_id = ?",
                (labeler_id,),
            ).fetchone()
            count = int(row["n"]) if row else 0
            if count:
                raise StoreError(
                    f"{labeler['name']} has {count} {what}; a labeler "
                    "with records cannot be deleted, only renamed"
                )
        with self.db:
            self.db.execute(
                "DELETE FROM cancelled_annotations WHERE labeler_id = ?",
                (labeler_id,),
            )
            self.db.execute("DELETE FROM labelers WHERE id = ?", (labeler_id,))
        return True

    @atomic_press("swapping the labeler names")
    def swap_labeler_names(
        self, first_id: int, second_id: int, actor: str | None = None
    ) -> None:
        if actor is not None:
            check_no_control_chars(actor, "who swaps these labeler names")
        if first_id == second_id:
            raise StoreError(
                "choose two different labelers to swap names; "
                "swapping a labeler with the same labeler changes "
                "nothing and nothing was saved"
            )
        first, second = self.get_labeler(first_id), self.get_labeler(second_id)
        if not first or not second:
            missing = first_id if not first else second_id
            raise StoreError(f"labeler {missing} not found; nothing was saved")
        self._refuse_labeler_delivered([first_id, second_id], "the labeler names")
        with self.atomic("swapping the labeler names"):
            self.db.execute(
                "UPDATE labelers SET name = ? WHERE id = ?",
                (f"__swap__{first_id}", first_id),
            )
            self.db.execute(
                "UPDATE labelers SET name = ? WHERE id = ?",
                (first["name"], second_id),
            )
            self.db.execute(
                "UPDATE labelers SET name = ? WHERE id = ?",
                (second["name"], first_id),
            )
            self._event(
                None,
                None,
                "labeler_names_swapped",
                actor,
                f"{first['name']!r} <-> {second['name']!r}; answers "
                "stay attached to their original labeler records",
            )

    def list_labeler_name_swaps(self) -> list[LabelerNameSwapRow]:
        """Every recorded name swap, newest first, whole register."""
        return [
            {
                "id": int(row["id"]),
                "actor": (str(row["actor"]) if row["actor"] is not None else None),
                "detail": (str(row["detail"]) if row["detail"] is not None else None),
                "created_at": str(row["created_at"]),
            }
            for row in self.db.execute(
                "SELECT id, actor, detail, created_at FROM events "
                "WHERE kind = 'labeler_names_swapped' ORDER BY id DESC"
            )
        ]

    @atomic_press("merging the labeler records")
    def merge_labelers(
        self, keep_id: int, merged_id: int, actor: str | None = None
    ) -> int:
        if actor is not None:
            check_no_control_chars(actor, "who merges these labeler records")
        keep, merged = self.get_labeler(keep_id), self.get_labeler(merged_id)
        if not keep or not merged:
            missing = keep_id if not keep else merged_id
            raise StoreError(f"labeler {missing} not found; nothing was merged")
        if keep_id == merged_id:
            raise StoreError(
                "choose two different labelers to merge; nothing was merged"
            )
        self._refuse_labeler_delivered([keep_id, merged_id], "the labeler records")
        conflicts = self.db.execute(
            "SELECT i.external_id FROM assignments a1 JOIN assignments a2 "
            "ON a1.item_id = a2.item_id JOIN items i ON i.id = a1.item_id "
            "WHERE a1.labeler_id = ? AND a2.labeler_id = ?",
            (keep_id, merged_id),
        ).fetchall()
        if conflicts:
            raise StoreError(
                "both labelers worked on task(s) "
                + ", ".join(str(c["external_id"]) for c in conflicts)
                + "; merging would put two answers under one name"
            )
        snapshot: _MergeSnapshot = {
            "assignments": [
                int(r["id"])
                for r in self.db.execute(
                    "SELECT id FROM assignments WHERE labeler_id = ?", (merged_id,)
                )
            ],
            "submissions": [
                int(r["id"])
                for r in self.db.execute(
                    "SELECT id FROM submissions WHERE labeler_id = ?", (merged_id,)
                )
            ],
            "cancelled": [
                int(r["id"])
                for r in self.db.execute(
                    "SELECT id FROM cancelled_annotations WHERE labeler_id = ?",
                    (merged_id,),
                )
            ],
            "merged_name": merged["name"],
        }
        with self.atomic("merging the labeler records"):
            for table in ("assignments", "submissions", "cancelled_annotations"):
                self.db.execute(
                    f"UPDATE {table} SET labeler_id = ? WHERE labeler_id = ?",
                    (keep_id, merged_id),
                )
            cur = self.db.execute(
                "INSERT INTO labeler_merges (keep_id, merged_id, "
                "snapshot_json, merged_by, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    keep_id,
                    merged_id,
                    json.dumps(snapshot, ensure_ascii=False),
                    actor,
                    now_iso(),
                ),
            )
            if cur.lastrowid is None:
                raise StoreError(
                    "the labeler merge was not recorded; nothing was merged"
                )
            merge_id = int(cur.lastrowid)
            self._event(
                None,
                None,
                "labelers_merged",
                actor,
                f"{merged['name']!r} merged into {keep['name']!r}",
            )
        return merge_id

    @atomic_press("undoing the labeler merge")
    def undo_merge_labelers(self, merge_id: int, actor: str | None = None) -> bool:
        if actor is not None:
            check_no_control_chars(actor, "who undoes this labeler merge")
        found = self.db.execute(
            "SELECT * FROM labeler_merges WHERE id = ?", (merge_id,)
        ).fetchone()
        if not found:
            raise StoreError(f"labeler merge {merge_id} not found; nothing was changed")
        row = _merge_row(found)
        if row["undone_at"]:
            return False
        self._refuse_labeler_delivered(
            [row["keep_id"], row["merged_id"]], "the labeler records"
        )
        snapshot = _snapshot(row["snapshot_json"])
        with self.atomic("undoing the labeler merge"):
            pairs: tuple[
                tuple[str, Literal["assignments", "submissions", "cancelled"]], ...
            ] = (
                ("assignments", "assignments"),
                ("submissions", "submissions"),
                ("cancelled_annotations", "cancelled"),
            )
            for table, key in pairs:
                for record_id in snapshot[key]:
                    self.db.execute(
                        f"UPDATE {table} SET labeler_id = ? WHERE id = ?",
                        (row["merged_id"], record_id),
                    )
            self.db.execute(
                "UPDATE labeler_merges SET undone_at = ? WHERE id = ?",
                (now_iso(), merge_id),
            )
            self._event(
                None, None, "labeler_merge_undone", actor, f"merge #{merge_id} undone"
            )
        return True

    def list_labeler_merges(self) -> list[LabelerMergeRow]:
        return [
            _merge_row(r)
            for r in self.db.execute("SELECT * FROM labeler_merges ORDER BY id DESC")
        ]

    def list_labeler_merge_decision_events3995(
        self,
    ) -> list[LabelerMergeDecisionRow3995]:
        """Every recorded merge/undo decision, newest first."""
        return [
            {
                "kind": str(r["kind"]),
                "actor": (str(r["actor"]) if r["actor"] is not None else None),
                "detail": (str(r["detail"]) if r["detail"] is not None else None),
                "created_at": str(r["created_at"]),
            }
            for r in self.db.execute(
                "SELECT kind, actor, detail, created_at FROM events "
                "WHERE kind IN ('labelers_merged', 'labeler_merge_undone') "
                "ORDER BY id DESC"
            )
        ]
