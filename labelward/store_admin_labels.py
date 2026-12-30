"""Label-set admin methods split from store_admin.py; behavior unchanged."""

import json
from typing import TypedDict

from .store_common import (
    KindDecisionRow,
    StoreError,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    identity_key,
    kind_decision_events,
)
from .store_contract import StoreContract


class _BatchRow(TypedDict):
    """The batch fields label-set admin reads (batches table row)."""

    label_set: list[str]
    task_type: str
    instruction_version_id: int | None


LabelChangeDecisionRow4030 = KindDecisionRow


class _Annotation(TypedDict, total=False):
    """One stored box annotation; only its label is read or renamed."""

    label: str
    bbox: list[float]


def _annotations(payload: str) -> list[_Annotation]:
    """Stored box annotations as written; shape checked by writers."""
    loaded: list[_Annotation] = json.loads(payload)
    return loaded


class StoreAdminLabelsMixin(StoreContract):
    # ------------------------------------------- label set and labelers

    def add_label(
        self, batch_id: int, label: str, actor: str | None = None
    ) -> list[str]:
        check_no_control_chars(actor or "", "who changes the label set")
        check_no_control_chars(label, "label name")
        label = canonical_name(label)
        if not label:
            raise StoreError("label name is required")
        check_name_length(label, "label name")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "its label set")
        for existing in batch["label_set"]:
            if identity_key(existing) == identity_key(label):
                raise StoreError(
                    f"label {label!r} is already in the set as "
                    f"{existing!r}; nothing was saved"
                )
        labels = batch["label_set"] + [label]
        with self.db:
            self.db.execute(
                "UPDATE batches SET label_set_json = ? WHERE id = ?",
                (json.dumps(labels, ensure_ascii=False), batch_id),
            )
            self._event(batch_id, None, "label_added", actor, label)
        return labels

    def remove_label(self, batch_id: int, label: str, actor: str | None = None) -> bool:
        check_no_control_chars(actor or "", "who changes the label set")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "its label set")
        if label not in batch["label_set"]:
            return False
        used: int = int(
            self.db.execute(
                "SELECT COUNT(DISTINCT s.item_id) AS n FROM submissions s "
                "JOIN items i ON i.id = s.item_id WHERE i.batch_id = ? "
                "AND s.label = ?",
                (batch_id, label),
            ).fetchone()["n"]
        )
        used_final: int = int(
            self.db.execute(
                "SELECT COUNT(*) AS n FROM adjudications a JOIN items i "
                "ON i.id = a.item_id WHERE i.batch_id = ? AND a.final_label = ?",
                (batch_id, label),
            ).fetchone()["n"]
        )
        # Box work carries the label inside annotations, not in the
        # label/final_label columns; a label used in any answer or
        # final box set is in use exactly the same way.
        for table in ("submissions", "adjudications"):
            column = (
                "annotations_json"
                if table == "submissions"
                else "final_annotations_json"
            )
            rows = self.db.execute(
                f"SELECT t.{column} AS payload FROM {table} t "
                "JOIN items i ON i.id = t.item_id WHERE i.batch_id = ?",
                (batch_id,),
            ).fetchall()
            in_boxes = sum(
                1
                for row in rows
                if any(
                    ann.get("label") == label and ann.get("bbox")
                    for ann in _annotations(row["payload"])
                )
            )
            if table == "submissions":
                used += in_boxes
            else:
                used_final += in_boxes
        if used or used_final:
            raise StoreError(
                f"label {label!r} is used on {used} labeled task(s) and "
                f"{used_final} adjudicated final(s); reassign those labels "
                "first, then remove it"
            )
        labels = [entry for entry in batch["label_set"] if entry != label]
        if not labels:
            raise StoreError("a batch needs at least one label")
        with self.db:
            self.db.execute(
                "UPDATE batches SET label_set_json = ? WHERE id = ?",
                (json.dumps(labels, ensure_ascii=False), batch_id),
            )
            self._event(batch_id, None, "label_removed", actor, label)
        return True

    def rename_label(
        self,
        batch_id: int,
        old_label: str,
        new_label: str,
        actor: str | None = None,
    ) -> list[str]:
        check_no_control_chars(actor or "", "who changes the label set")
        check_no_control_chars(new_label, "label name")
        new_label = canonical_name(new_label)
        if not new_label:
            raise StoreError("new label name is required")
        check_name_length(new_label, "label name")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        if self._has_deliveries(batch_id):
            raise StoreError(
                "this batch has been delivered, so its labels cannot "
                "be renamed quietly here — the delivered files carry "
                "the old name; use Correct delivered final on the "
                "task page for a wrong final, with a new fact and a "
                "written reason, beside the frozen old delivery"
            )
        if old_label not in batch["label_set"]:
            raise StoreError(f"label {old_label!r} is not in the set")
        for existing in batch["label_set"]:
            if existing != old_label and identity_key(existing) == identity_key(
                new_label
            ):
                raise StoreError(
                    f"label {new_label!r} is already in the set as "
                    f"{existing!r}; nothing was saved"
                )
        labels = [
            new_label if entry == old_label else entry for entry in batch["label_set"]
        ]
        with self.db:
            self.db.execute(
                "UPDATE batches SET label_set_json = ? WHERE id = ?",
                (json.dumps(labels, ensure_ascii=False), batch_id),
            )
            # Current answers and finals show the new name; history keeps
            # the old name (submission_history and events are untouched).
            for table, column in (
                ("submissions", "label"),
                ("adjudications", "final_label"),
            ):
                self.db.execute(
                    f"UPDATE {table} SET {column} = ? WHERE {column} = ? "
                    f"AND item_id IN (SELECT id FROM items WHERE batch_id = ?)",
                    (new_label, old_label, batch_id),
                )
            for table, column in (
                ("submissions", "annotations_json"),
                ("adjudications", "final_annotations_json"),
            ):
                for row in self.db.execute(
                    f"SELECT t.id, t.{column} AS payload FROM {table} t "
                    "JOIN items i ON i.id = t.item_id "
                    "WHERE i.batch_id = ?",
                    (batch_id,),
                ).fetchall():
                    annotations = _annotations(row["payload"])
                    changed = False
                    for ann in annotations:
                        if ann.get("label") == old_label:
                            ann["label"] = new_label
                            changed = True
                    if changed:
                        self.db.execute(
                            f"UPDATE {table} SET {column} = ? WHERE id = ?",
                            (json.dumps(annotations, ensure_ascii=False), row["id"]),
                        )
            self._event(
                batch_id,
                None,
                "label_renamed",
                actor,
                f"{old_label!r} -> {new_label!r}",
            )
        return labels

    def list_label_change_decision_events4030(
        self,
    ) -> list[LabelChangeDecisionRow4030]:
        """Every recorded label-change decision, newest first."""
        return kind_decision_events(
            self.db,
            ["label_added", "label_renamed", "label_removed"],
        )
