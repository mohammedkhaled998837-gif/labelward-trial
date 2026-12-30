"""Row insertion helpers for batch import."""

import json
from collections.abc import Mapping, Sequence

from .import_common import ImportedAnnotation
from .store_batches_types import (
    _StoredAnnotation,
)
from .store_common import (
    StoreError,
    canonical_name,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract


class StoreBatchesImportInsertMixin(StoreContract):
    def _labeler_id_in_transaction(self, name: str) -> int:
        # Labeler identity is canonical, as add_labeler reads it:
        # an imported spelling differing only in case, format
        # characters, or whitespace is the same person, never a
        # second labeler splitting answers and wages.
        name = canonical_name(name)
        for row in self.db.execute("SELECT id, name FROM labelers"):
            if identity_key(str(row["name"])) == identity_key(name):
                return int(row["id"])
        cur = self.db.execute(
            "INSERT INTO labelers (name, created_at) VALUES (?, ?)",
            (name, now_iso()),
        )
        if cur.lastrowid is None:
            raise StoreError(
                f"labeler {name!r} could not be recorded; nothing was imported"
            )
        return cur.lastrowid

    @staticmethod
    def _submission_annotations(
        active_annotations: list[ImportedAnnotation],
    ) -> list[_StoredAnnotation]:
        return [
            {
                "label": a["label"],
                "bbox": a["bbox"],
                "coord": a["coord"],
                "extra": a.get("extra") or {},
            }
            for a in active_annotations
        ]

    def _insert_assignment(
        self,
        batch_id: int,
        item_id: int,
        labeler_id: int,
        kind: str,
        status: str,
        instruction_version_id: int | None = None,
    ) -> int | None:
        cur = self.db.execute(
            "INSERT INTO assignments (batch_id, item_id, labeler_id, kind, "
            "status, instruction_version_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                batch_id,
                item_id,
                labeler_id,
                kind,
                status,
                instruction_version_id,
                now_iso(),
            ),
        )
        return cur.lastrowid

    def _insert_submission(
        self,
        assignment_id: int,
        item_id: int,
        labeler_id: int,
        annotations: Sequence[Mapping[str, object]],
        task_type: str,
    ) -> int:
        first_label = annotations[0].get("label") if annotations else None
        label = (
            first_label
            if (task_type == "classification" and isinstance(first_label, str))
            else None
        )
        cur = self.db.execute(
            "INSERT INTO submissions (assignment_id, item_id, labeler_id, label, "
            "annotations_json, status, revision, submitted_at) "
            "VALUES (?, ?, ?, ?, ?, 'active', 1, ?)",
            (
                assignment_id,
                item_id,
                labeler_id,
                label,
                json.dumps(
                    [dict(annotation) for annotation in annotations],
                    ensure_ascii=False,
                ),
                now_iso(),
            ),
        )
        if cur.lastrowid is None:
            raise StoreError("the answer could not be recorded; nothing was saved")
        return cur.lastrowid
