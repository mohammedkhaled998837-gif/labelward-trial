"""Reading assignments and validating and recording submissions."""

import json
import math
import sqlite3
from typing import TYPE_CHECKING

from .store_common import (
    Annotation,
    StoreError,
    atomic_press,
    canonical_name,
    entry_date,
    identity_key,
    now_iso,
)
from .store_common import actual_date as _recorded_date_value
from .store_contract import StoreContract

if TYPE_CHECKING:
    pass
from .store_work_submit_types import AssignmentRow as AssignmentRow
from .store_work_submit_types import HistoryRow as HistoryRow
from .store_work_submit_types import OpenReworkRow as OpenReworkRow
from .store_work_submit_types import PreviousAnswerRow as PreviousAnswerRow
from .store_work_submit_types import StoredAnnotation as StoredAnnotation
from .store_work_submit_types import SubmissionRow as SubmissionRow
from .store_work_submit_types import _annotations as _annotations
from .store_work_submit_types import _BatchRow as _BatchRow
from .store_work_submit_types import _history_row as _history_row
from .store_work_submit_types import _ItemRow as _ItemRow
from .store_work_submit_types import _label_set as _label_set
from .store_work_submit_types import _metadata as _metadata
from .store_work_submit_types import _open_rework_row as _open_rework_row
from .store_work_submit_types import _opt_float as _opt_float
from .store_work_submit_types import _opt_int as _opt_int
from .store_work_submit_types import _opt_str as _opt_str
from .store_work_submit_types import _submission_row as _submission_row
from .store_work_submit_types import _SubmissionBase as _SubmissionBase


class StoreWorkSubmitMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _refuse_excluded_work(self, item: _ItemRow, action: str) -> None: ...

        def _refuse_quiet_final_change(self, item: _ItemRow) -> None: ...

        def _insert_submission(
            self,
            assignment_id: int,
            item_id: int,
            labeler_id: int,
            annotations: list[Annotation],
            task_type: str,
        ) -> int: ...

    def get_assignment(self, assignment_id: int) -> AssignmentRow | None:
        row = self.db.execute(
            "SELECT a.*, i.external_id, i.text, i.image, i.width, i.height, "
            "i.metadata_json, b.name AS batch_name, b.task_type, "
            "b.label_set_json, b.box_coord, l.name AS labeler_name "
            "FROM assignments a JOIN items i ON i.id = a.item_id "
            "JOIN batches b ON b.id = a.batch_id "
            "JOIN labelers l ON l.id = a.labeler_id WHERE a.id = ?",
            (assignment_id,),
        ).fetchone()
        if not row:
            return None
        assignment: AssignmentRow = {
            "id": int(row["id"]),
            "batch_id": int(row["batch_id"]),
            "item_id": int(row["item_id"]),
            "labeler_id": int(row["labeler_id"]),
            "kind": str(row["kind"]),
            "status": str(row["status"]),
            "instruction_version_id": _opt_int(row["instruction_version_id"]),
            "created_at": str(row["created_at"]),
            "external_id": str(row["external_id"]),
            "text": _opt_str(row["text"]),
            "image": _opt_str(row["image"]),
            "width": _opt_float(row["width"]),
            "height": _opt_float(row["height"]),
            "batch_name": str(row["batch_name"]),
            "task_type": str(row["task_type"]),
            "box_coord": _opt_str(row["box_coord"]),
            "labeler_name": str(row["labeler_name"]),
            "metadata": _metadata(str(row["metadata_json"])),
            "label_set": _label_set(str(row["label_set_json"])),
            "submission": None,
            "open_rework": None,
        }
        sub = self.db.execute(
            "SELECT * FROM submissions WHERE assignment_id = ?", (assignment_id,)
        ).fetchone()
        submission = _submission_row(sub) if sub else None
        assignment["submission"] = submission
        if submission:
            history = [
                _history_row(r)
                for r in self.db.execute(
                    "SELECT * FROM submission_history WHERE submission_id = ? "
                    "ORDER BY id",
                    (submission["id"],),
                )
            ]
            submission["history"] = history
            if history:
                submission["original_label"] = history[0]["label"]
                submission["original_annotations"] = history[0]["annotations"]
            else:
                submission["original_label"] = submission["label"]
                submission["original_annotations"] = submission["annotations"]
        rework = self.db.execute(
            "SELECT * FROM rework_requests WHERE assignment_id = ? AND "
            "resolved_at IS NULL ORDER BY id DESC LIMIT 1",
            (assignment_id,),
        ).fetchone()
        assignment["open_rework"] = _open_rework_row(rework) if rework else None
        return assignment

    @staticmethod
    def _submission_dict(row: sqlite3.Row) -> SubmissionRow:
        return _submission_row(row)

    def _validate_submission_annotations(
        self,
        batch: _BatchRow,
        item: _ItemRow,
        annotations: list[Annotation],
    ) -> list[Annotation]:
        if not annotations:
            if batch["task_type"] == "detection":
                raise StoreError(
                    "add at least one box before submitting; an empty "
                    "box set is not recorded as an answer"
                )
            raise StoreError("choose a label before submitting")
        labels = batch["label_set"]
        # Label identity ignores letter case, Unicode format
        # characters, and whitespace spelling, as at import: a
        # look-alike answer is stored under the set's spelling
        # instead of being refused at this door for a spelling the
        # program elsewhere calls the same label.
        stored_spelling = {
            identity_key(label): canonical_name(label) for label in labels
        }
        for ann in annotations:
            resolved = stored_spelling.get(identity_key(ann.get("label") or ""))
            if resolved is None:
                raise StoreError(
                    f"label {ann.get('label')!r} is not in the batch label set"
                )
            ann["label"] = resolved
            bbox = ann.get("bbox")
            if batch["task_type"] == "detection":
                if not bbox or len(bbox) != 4:
                    raise StoreError("each box needs x, y, width, and height")
                x, y, width, height = (float(v) for v in bbox)
                if not all(math.isfinite(v) for v in (x, y, width, height)):
                    raise StoreError(
                        "box coordinates must be finite numbers; "
                        "NaN and infinity are not a box"
                    )
                if width <= 0 or height <= 0 or x < 0 or y < 0:
                    raise StoreError(
                        "box x and y must be at least 0 and width and height above 0"
                    )
                coord = ann.get("coord") or batch.get("box_coord") or "pixels"
                if coord == "percent" and (x + width > 100 or y + height > 100):
                    raise StoreError("box runs past the image edge (percent)")
                if coord == "pixels":
                    if item["width"] and x + width > item["width"]:
                        raise StoreError("box runs past the image width")
                    if item["height"] and y + height > item["height"]:
                        raise StoreError("box runs past the image height")
                ann["bbox"] = [x, y, width, height]
                ann["coord"] = coord
        if batch["task_type"] == "classification" and len(annotations) != 1:
            raise StoreError("a classification task takes exactly one label")
        return annotations

    def list_previous_answers(self, batch_id: int) -> list[PreviousAnswerRow]:
        """Every replaced previous answer in the batch, newest
        first: the same submission_history rows submit() archives."""
        return [
            {
                "id": int(r["id"]),
                "external_id": str(r["external_id"]),
                "labeler_name": str(r["labeler_name"]),
                "label": _opt_str(r["label"]),
                "annotations": _annotations(str(r["annotations_json"])),
                "submitted_at": str(r["submitted_at"]),
                "archived_at": str(r["archived_at"]),
                "note": _opt_str(r["note"]),
            }
            for r in self.db.execute(
                "SELECT h.id, h.label, h.annotations_json, h.submitted_at, "
                "h.archived_at, h.note, i.external_id, l.name AS labeler_name "
                "FROM submission_history h "
                "JOIN submissions s ON s.id = h.submission_id "
                "JOIN assignments a ON a.id = s.assignment_id "
                "JOIN items i ON i.id = a.item_id "
                "JOIN labelers l ON l.id = a.labeler_id "
                "WHERE a.batch_id = ? ORDER BY h.id DESC",
                (batch_id,),
            )
        ]

    @atomic_press("saving the submission")
    def submit(
        self,
        assignment_id: int,
        annotations: list[Annotation],
        recorded_date: str | None = None,
    ) -> int:
        resolved_date = _recorded_date_value(recorded_date, "rework recorded date")
        assignment = self.get_assignment(assignment_id)
        if not assignment:
            raise StoreError("assignment not found")
        # A cancelled assignment is un-cancelled by submitting a real
        # label; the cancelled record itself stays in history.
        batch = self.get_batch(assignment["batch_id"])
        if batch is None:
            raise StoreError("batch not found; nothing was saved")
        item = self.get_item(assignment["item_id"])
        if item is None:
            raise StoreError("task not found; nothing was saved")
        self._refuse_archived_batch(assignment["batch_id"])
        self._refuse_excluded_work(item, "labeled")
        self._refuse_quiet_final_change(item)
        copied: list[Annotation] = []
        for ann in annotations:
            entry: Annotation = {"label": ann["label"]}
            if "bbox" in ann:
                entry["bbox"] = list(ann["bbox"]) if ann["bbox"] else ann["bbox"]
            if "coord" in ann:
                entry["coord"] = ann["coord"]
            copied.append(entry)
        annotations = self._validate_submission_annotations(batch, item, copied)
        label = (
            annotations[0]["label"]
            if (batch["task_type"] == "classification")
            else None
        )
        with self.atomic("saving the submission"):
            existing = self.db.execute(
                "SELECT * FROM submissions WHERE assignment_id = ?",
                (assignment_id,),
            ).fetchone()
            if existing:
                self.db.execute(
                    "INSERT INTO submission_history (submission_id, label, "
                    "annotations_json, submitted_at, archived_at, note) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        existing["id"],
                        existing["label"],
                        existing["annotations_json"],
                        existing["submitted_at"],
                        now_iso(),
                        "replaced after rework"
                        if assignment["status"] == "rework"
                        else "replaced by a new submission",
                    ),
                )
                self.db.execute(
                    "UPDATE submissions SET label = ?, annotations_json = ?, "
                    "status = 'active', revision = revision + 1, "
                    "submitted_at = ? WHERE id = ?",
                    (
                        label,
                        json.dumps(annotations, ensure_ascii=False),
                        now_iso(),
                        existing["id"],
                    ),
                )
                submission_id = int(existing["id"])
            else:
                submission_id = self._insert_submission(
                    assignment_id,
                    assignment["item_id"],
                    assignment["labeler_id"],
                    annotations,
                    batch["task_type"],
                )
            self.db.execute(
                "UPDATE assignments SET status = 'submitted' WHERE id = ?",
                (assignment_id,),
            )
            # Record the answer given for the send-back on the rework
            # request itself, so the quality report still states it
            # after any later correction of the same task.
            self.db.execute(
                "UPDATE rework_requests SET resolved_at = ?, "
                "resolved_recorded_date = ?, "
                "answer_label = ?, answer_annotations_json = ? WHERE "
                "assignment_id = ? AND resolved_at IS NULL",
                (
                    now_iso(),
                    resolved_date or entry_date(),
                    label,
                    json.dumps(annotations, ensure_ascii=False),
                    assignment_id,
                ),
            )
            self._event(
                assignment["batch_id"],
                assignment["item_id"],
                "submitted",
                assignment["labeler_name"],
                f"task {assignment['external_id']}",
            )
        return submission_id

    # ------------------------------------------------- adjudication / rework

    def _event(
        self,
        batch_id: int | None,
        item_id: int | None,
        kind: str,
        actor: str | None,
        detail: str,
    ) -> None:
        self.db.execute(
            "INSERT INTO events (batch_id, item_id, kind, actor, detail, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (batch_id, item_id, kind, actor, detail, now_iso()),
        )
