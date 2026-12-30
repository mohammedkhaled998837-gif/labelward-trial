"""Final-label corrections on delivered batches."""

import json
from typing import TYPE_CHECKING

from .store_admin_types import (
    AllFinalCorrectionRow,
    FinalCorrectionRow,
    PreviousSnapshotRow,
)
from .store_batches_types import ItemRow
from .store_common import (
    Annotation,
    StoreError,
    annotations_text,
    entry_date,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_delivery_types import (
    correction_row,
)


class StoreDeliveryCorrectionsMixin(StoreContract):
    if TYPE_CHECKING:
        from .store_quality_types import QualityReportRow

        # Provided by sibling store mixins in the Store MRO.

        def adjudicate(
            self,
            item_id: int,
            final_annotations: list[Annotation],
            reason: str | None,
            adjudicator: str | None,
            _correction: bool = False,
        ) -> str: ...

    def list_final_corrections(self, batch_id: int) -> list[FinalCorrectionRow]:
        return [
            correction_row(r)
            for r in self.db.execute(
                "SELECT * FROM final_corrections WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]

    def list_all_final_corrections(self) -> list[AllFinalCorrectionRow]:
        """Every final correction across batches, newest first,
        with the batch name as recorded now; read only."""
        rows: list[AllFinalCorrectionRow] = []
        for r in self.db.execute(
            "SELECT c.*, b.name AS batch_name FROM final_corrections c "
            "JOIN batches b ON b.id = c.batch_id ORDER BY c.id DESC"
        ):
            row = correction_row(r)
            rows.append({**row, "batch_name": str(r["batch_name"])})
        return rows

    def get_final_correction(self, correction_id: int) -> FinalCorrectionRow | None:
        row = self.db.execute(
            "SELECT * FROM final_corrections WHERE id = ?",
            (correction_id,),
        ).fetchone()
        return correction_row(row) if row else None

    def final_snapshot(self, item_id: int) -> PreviousSnapshotRow:
        state = self.item_state(item_id)
        return {
            "final": state["final"],
            "adjudication": state["adjudication"],
            "accepted_single": state["accepted_single"],
        }

    def apply_corrected_final(
        self,
        item_id: int,
        final_annotations: list[Annotation],
        reason: str,
        corrected_by: str,
    ) -> None:
        """Replace the final with an adjudicated correction.

        The caller (exporters.correct_final) has already previewed
        the diff and frozen the old delivery version; this only
        moves the decision, preserving the old one in the
        correction record it writes next.
        """
        with self.atomic("correcting the final label"):
            self.db.execute(
                "DELETE FROM accepted_singles WHERE item_id = ?",
                (item_id,),
            )
            self.adjudicate(
                item_id, final_annotations, reason, corrected_by, _correction=True
            )

    def record_final_correction(
        self,
        item: ItemRow,
        previous_snapshot: PreviousSnapshotRow,
        previous_version_no: int,
        new_annotations: list[Annotation],
        new_fact: str,
        reason: str,
        corrected_by: str,
        version_no: int,
        diff: dict[str, object],
        affected: dict[str, object],
        recorded_date_value: str | None = None,
    ) -> FinalCorrectionRow:
        previous = previous_snapshot.get("final")
        batch = self.get_batch(item["batch_id"])
        if batch is None:
            raise StoreError(f"batch {item['batch_id']} not found; nothing was saved")
        new_label = (
            new_annotations[0]["label"]
            if batch["task_type"] == "classification"
            else None
        )
        with self.atomic("recording the final correction"):
            self.db.execute(
                "UPDATE final_corrections SET status = 'superseded' "
                "WHERE item_id = ? AND status = 'current'",
                (item["id"],),
            )
            cur = self.db.execute(
                "INSERT INTO final_corrections (batch_id, item_id, "
                "external_id, previous_provenance, previous_label, "
                "previous_annotations_json, previous_reason, previous_by, "
                "previous_version_no, new_label, new_annotations_json, "
                "new_fact, reason, corrected_by, created_at, "
                "recorded_date, version_no, status, "
                "previous_snapshot_json, diff_json, affected_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, 'current', ?, ?, ?)",
                (
                    item["batch_id"],
                    item["id"],
                    item["external_id"],
                    previous.get("provenance") if previous else None,
                    previous.get("label") if previous else None,
                    json.dumps(
                        previous.get("annotations") or [] if previous else [],
                        ensure_ascii=False,
                    ),
                    previous.get("reason") if previous else None,
                    previous.get("by") if previous else None,
                    previous_version_no,
                    new_label,
                    json.dumps(new_annotations, ensure_ascii=False),
                    new_fact,
                    reason,
                    corrected_by,
                    now_iso(),
                    recorded_date(recorded_date_value, "correction recorded date")
                    or entry_date(),
                    version_no,
                    json.dumps(previous_snapshot, ensure_ascii=False),
                    json.dumps(diff, ensure_ascii=False),
                    json.dumps(affected, ensure_ascii=False),
                ),
            )
            correction_id = cur.lastrowid
            if correction_id is None:
                raise StoreError(
                    f"task {item['external_id']} correction was not "
                    "recorded; nothing was saved"
                )
            previous_text = (
                previous.get("label") if previous else None
            ) or annotations_text(previous.get("annotations") or [] if previous else [])
            self._event(
                item["batch_id"],
                item["id"],
                "final_corrected",
                corrected_by,
                f"task {item['external_id']}: "
                f"{previous_text} "
                f"({previous.get('provenance') if previous else None}) -> "
                f"{new_label or annotations_text(new_annotations)} "
                f"(adjudicated), delivery version "
                f"{previous_version_no} -> {version_no}; "
                f"new fact: {new_fact} — {reason}",
            )
        recorded = self.get_final_correction(correction_id)
        if recorded is None:
            raise StoreError(
                f"task {item['external_id']} correction was not "
                "recorded; nothing was saved"
            )
        return recorded
