"""Domain methods split from store.py; behavior unchanged."""

import json

from .store_batches_assign import StoreBatchesAssignMixin
from .store_batches_import import StoreBatchesImportMixin
from .store_batches_labelers import StoreBatchesLabelersMixin
from .store_batches_types import (
    BatchRow,
    ImportReportRow,
    ItemRow,
    _import_report_row,
    _opt_float,
    _opt_int,
    _opt_str,
    _str_dict,
    _str_list,
)
from .store_common import (
    IMPORT_REPORT_CSV_HEADER,
    _csv_cell,
    csv_text,
    import_report_csv_cells,
)
from .store_contract import StoreContract


class StoreBatchesMixin(
    StoreBatchesLabelersMixin,
    StoreBatchesAssignMixin,
    StoreBatchesImportMixin,
    StoreContract,
):
    def get_import_report(self, report_id: int) -> ImportReportRow | None:
        row = self.db.execute(
            "SELECT * FROM import_reports WHERE id = ?", (report_id,)
        ).fetchone()
        if not row:
            return None
        return _import_report_row(row)

    def import_report_csv(self, report_id: int) -> bytes | None:
        """One import report as CSV: the same counts, errors and
        warnings the report screen shows, formula cells escaped."""
        report = self.get_import_report(report_id)
        if not report:
            return None
        return csv_text(
            [
                *IMPORT_REPORT_CSV_HEADER,
                "annotations_read",
                "annotations_imported",
                "annotations_rejected",
                "annotations_cancelled",
                "content_hash",
                "created_at",
                "errors",
                "warnings",
            ],
            [
                [
                    *import_report_csv_cells(report),
                    _csv_cell(report["annotations_read"]),
                    _csv_cell(report["annotations_imported"]),
                    _csv_cell(report["annotations_rejected"]),
                    _csv_cell(report["annotations_cancelled"]),
                    _csv_cell(report["content_hash"] or ""),
                    _csv_cell(report["created_at"]),
                    _csv_cell("\n".join(report["errors"])),
                    _csv_cell("\n".join(report["warnings"])),
                ]
            ],
        ).encode()

    def count_import_reports(self) -> int:
        return int(self.db.execute("SELECT COUNT(*) FROM import_reports").fetchone()[0])

    def list_import_reports(self, limit: int = 10) -> list[ImportReportRow]:
        rows = self.db.execute(
            "SELECT * FROM import_reports ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_import_report_row(row) for row in rows]

    # --------------------------------------------------------------- batches

    def get_batch(self, batch_id: int) -> BatchRow | None:
        row = self.db.execute(
            "SELECT * FROM batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if not row:
            return None
        project_id = _opt_int(row["project_id"])
        project = self.get_project(project_id) if project_id else None
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "task_type": str(row["task_type"]),
            "source_format": str(row["source_format"]),
            "box_coord": _opt_str(row["box_coord"]),
            "overlap_count": _opt_int(row["overlap_count"]),
            "quality_bar_percent": _opt_float(row["quality_bar_percent"]),
            "quality_bar_set_by": _opt_str(row["quality_bar_set_by"]),
            "content_hash": _opt_str(row["content_hash"]),
            "label_from_name": _opt_str(row["label_from_name"]),
            "instruction_version_id": _opt_int(row["instruction_version_id"]),
            "project_id": project_id,
            "created_at": str(row["created_at"]),
            "recorded_date": _opt_str(row["recorded_date"]),
            "label_set": _str_list(str(row["label_set_json"]), "batch label set"),
            "project_name": project["name"] if project else None,
            "archived_at": _opt_str(row["archived_at"]),
            "archived_by": _opt_str(row["archived_by"]),
            "archive_reason": _opt_str(row["archive_reason"]),
            "item_count": int(
                self.db.execute(
                    "SELECT COUNT(*) AS n FROM items WHERE batch_id = ? "
                    "AND NOT EXISTS (SELECT 1 FROM gold_tasks g "
                    "WHERE g.item_id = items.id)",
                    (batch_id,),
                ).fetchone()["n"]
            ),
        }

    def list_batches(self) -> list[BatchRow]:
        ids = [
            int(r["id"])
            for r in self.db.execute("SELECT id FROM batches ORDER BY id DESC")
        ]
        batches: list[BatchRow] = []
        for batch_id in ids:
            batch = self.get_batch(batch_id)
            if batch is not None:
                batches.append(batch)
        return batches

    def list_items(self, batch_id: int) -> list[ItemRow]:
        # source_json is the raw imported record; loading it for a
        # whole batch puts the file in memory again at scale, and no
        # screen reads it from a list. get_item still returns it.
        items: list[ItemRow] = []
        for row in self.db.execute(
            "SELECT id, batch_id, external_id, text, image, width, "
            "height, metadata_json, position FROM items "
            "WHERE batch_id = ? AND NOT EXISTS (SELECT 1 FROM gold_tasks g "
            "WHERE g.item_id = items.id) ORDER BY position",
            (batch_id,),
        ):
            items.append(
                {
                    "id": int(row["id"]),
                    "batch_id": int(row["batch_id"]),
                    "external_id": str(row["external_id"]),
                    "text": _opt_str(row["text"]),
                    "image": _opt_str(row["image"]),
                    "width": _opt_float(row["width"]),
                    "height": _opt_float(row["height"]),
                    "position": int(row["position"]),
                    "metadata": _str_dict(
                        json.loads(str(row["metadata_json"])), "stored task metadata"
                    ),
                    "source": None,
                }
            )
        return items

    def get_item(self, item_id: int) -> ItemRow | None:
        row = self.db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return None
        return {
            "id": int(row["id"]),
            "batch_id": int(row["batch_id"]),
            "external_id": str(row["external_id"]),
            "text": _opt_str(row["text"]),
            "image": _opt_str(row["image"]),
            "width": _opt_float(row["width"]),
            "height": _opt_float(row["height"]),
            "position": int(row["position"]),
            "metadata": _str_dict(
                json.loads(str(row["metadata_json"])), "stored task metadata"
            ),
            "source": _str_dict(
                json.loads(str(row["source_json"])), "stored task source record"
            ),
        }
