"""Domain methods split from store.py; behavior unchanged."""

import hashlib
import json

from .store_common import (
    StoreError,
    check_no_control_chars,
    check_text_length,
    entry_date,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_delivery_corrections import StoreDeliveryCorrectionsMixin
from .store_delivery_types import (
    AllDeliveryRow4046,
    AllDeliveryVersionRow4046,
    DeliveryContentRow,
    DeliveryRow,
    DeliveryVersionRow,
    SignatureEntry,
    delivery_content_row,
    delivery_row,
    version_row,
)


class StoreDeliveryMixin(StoreDeliveryCorrectionsMixin, StoreContract):
    def clear_quality_bar(self, batch_id: int, actor: str | None) -> None:
        check_no_control_chars(actor or "", "who clears the quality bar")
        if not self.get_batch(batch_id):
            raise StoreError(f"batch {batch_id} not found; nothing was saved")
        self._refuse_archived_batch(batch_id)
        self._refuse_delivered_batch(batch_id, "its quality bar")
        with self.atomic("recording the delivery"):
            self.db.execute(
                "UPDATE batches SET quality_bar_percent = NULL, "
                "quality_bar_set_by = NULL WHERE id = ?",
                (batch_id,),
            )
            self._event(batch_id, None, "quality_bar_cleared", actor, "")

    # ------------------------------------------------------------ deliveries
    # A delivery version is a frozen package: its files are recorded
    # with content and SHA-256 and never rewritten. A changed final
    # state, or an explicit final correction, starts the next version
    # beside the old one; withdrawing a correction makes the prior
    # version current again and marks the corrected one withdrawn.

    def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]:
        return [
            version_row(r)
            for r in self.db.execute(
                "SELECT * FROM delivery_versions WHERE batch_id = ? "
                "ORDER BY version_no",
                (batch_id,),
            )
        ]

    def current_delivery_version(self, batch_id: int) -> DeliveryVersionRow | None:
        row = self.db.execute(
            "SELECT * FROM delivery_versions WHERE batch_id = ? "
            "AND status = 'current' ORDER BY version_no DESC LIMIT 1",
            (batch_id,),
        ).fetchone()
        return version_row(row) if row else None

    def delivery_signature(self, batch_id: int) -> list[SignatureEntry]:
        """The final state a delivery version freezes, as plain data."""
        quality = self.quality(batch_id)
        return [
            {
                "external_id": state["item"]["external_id"],
                "final_label": (state["final"]["label"] if state["final"] else None),
                "final_annotations": (
                    state["final"]["annotations"] if state["final"] else []
                ),
                "provenance": (
                    state["final"]["provenance"] if state["final"] else None
                ),
                "excluded": bool(state.get("exclusion")),
            }
            for state in quality["states"]
        ]

    def ensure_delivery_version(
        self,
        batch_id: int,
        signature: list[SignatureEntry],
        reason: str | None = None,
        created_by: str | None = None,
        kind: str = "delivery",
        correction_id: int | None = None,
        force_new: bool = False,
        recorded_date_value: str | None = None,
    ) -> DeliveryVersionRow:
        current = self.current_delivery_version(batch_id)
        if current and not force_new:
            frozen = current["snapshot"].get("signature")
            if frozen is None or frozen == signature:
                if frozen is None:
                    self.update_delivery_version_snapshot(
                        current["id"], {"signature": signature}
                    )
                    current = self.current_delivery_version(batch_id)
                    if current is None:
                        raise StoreError(
                            f"batch {batch_id} current delivery version "
                            "disappeared while its snapshot was recorded; "
                            "nothing was saved"
                        )
                return current
        with self.atomic("recording the delivery"):
            if current:
                self.db.execute(
                    "UPDATE delivery_versions SET status = 'superseded' WHERE id = ?",
                    (current["id"],),
                )
            row = self.db.execute(
                "SELECT COALESCE(MAX(version_no), 0) AS n "
                "FROM delivery_versions WHERE batch_id = ?",
                (batch_id,),
            ).fetchone()
            version_no = int(row["n"]) + 1 if row else 1
            cur = self.db.execute(
                "INSERT INTO delivery_versions (batch_id, version_no, "
                "kind, correction_id, reason, created_by, created_at, "
                "recorded_date, supersedes_version_id, status, "
                "snapshot_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'current', ?)",
                (
                    batch_id,
                    version_no,
                    kind,
                    correction_id,
                    reason,
                    created_by,
                    now_iso(),
                    recorded_date(recorded_date_value, "delivery recorded date")
                    or entry_date(),
                    current["id"] if current else None,
                    json.dumps({"signature": signature}, ensure_ascii=False),
                ),
            )
            version_id = cur.lastrowid
        stored = self.db.execute(
            "SELECT * FROM delivery_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if stored is None:
            raise StoreError(
                f"batch {batch_id} delivery version was not recorded; nothing was saved"
            )
        return version_row(stored)

    def update_delivery_version_snapshot(
        self, version_id: int, extra: dict[str, object]
    ) -> None:
        row = self.db.execute(
            "SELECT snapshot_json FROM delivery_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if not row:
            return
        loaded: object = json.loads(row["snapshot_json"] or "{}")
        if not isinstance(loaded, dict):
            raise StoreError(
                "the stored delivery version snapshot is not named "
                "fields; nothing was changed"
            )
        snapshot = {str(key): value for key, value in loaded.items()}
        snapshot.update(extra)
        with self.atomic("recording the delivery"):
            self.db.execute(
                "UPDATE delivery_versions SET snapshot_json = ? WHERE id = ?",
                (json.dumps(snapshot, ensure_ascii=False), version_id),
            )

    def record_delivery(
        self,
        batch_id: int,
        fmt: str,
        filename: str,
        content: bytes,
        delivered_count: int,
        excluded: list[dict[str, str]],
        note: str | None = None,
        created_by: str | None = None,
        version: DeliveryVersionRow | None = None,
        recorded_date_value: str | None = None,
    ) -> int:
        check_text_length(note, "delivery note")
        check_no_control_chars(note or "", "delivery note", allow_newlines=True)
        check_no_control_chars(created_by or "", "who delivered this")
        if version is None:
            version = self.ensure_delivery_version(
                batch_id,
                self.delivery_signature(batch_id),
                reason=note,
                created_by=created_by,
            )
        previous = self.db.execute(
            "SELECT id FROM deliveries WHERE batch_id = ? AND format = ? "
            "ORDER BY id DESC LIMIT 1",
            (batch_id, fmt),
        ).fetchone()
        with self.atomic("recording the delivery"):
            cur = self.db.execute(
                "INSERT INTO deliveries (batch_id, format, filename, content, "
                "sha256, delivered_count, excluded_count, excluded_json, "
                "note, created_by, created_at, recorded_date, "
                "supersedes_id, version_id, version_no) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    batch_id,
                    fmt,
                    filename,
                    content,
                    hashlib.sha256(content).hexdigest(),
                    delivered_count,
                    len(excluded),
                    json.dumps(excluded, ensure_ascii=False),
                    note,
                    created_by,
                    now_iso(),
                    recorded_date(recorded_date_value, "delivery recorded date")
                    or (version.get("recorded_date") if version else None)
                    or entry_date(),
                    previous["id"] if previous else None,
                    version["id"],
                    version["version_no"],
                ),
            )
            delivery_id = cur.lastrowid
            if delivery_id is None:
                raise StoreError(
                    f"batch {batch_id} delivery was not recorded; nothing was saved"
                )
            self._event(
                batch_id,
                None,
                "delivered",
                created_by,
                f"{fmt} delivery #{delivery_id} ({filename}), "
                f"version {version['version_no']}, "
                f"{delivered_count} delivered, {len(excluded)} excluded"
                + (f", supersedes #{previous['id']}" if previous else ""),
            )
        return delivery_id

    def list_deliveries(self, batch_id: int) -> list[DeliveryRow]:
        return [
            delivery_row(r)
            for r in self.db.execute(
                "SELECT id, batch_id, format, filename, sha256, delivered_count, "
                "excluded_count, excluded_json, note, created_by, created_at, "
                "recorded_date, supersedes_id, version_id, version_no "
                "FROM deliveries "
                "WHERE batch_id = ? ORDER BY id",
                (batch_id,),
            )
        ]

    def list_all_delivery_versions4046(
        self,
    ) -> list[AllDeliveryVersionRow4046]:
        """Every frozen delivery version across batches, newest
        first, with its batch name as recorded now."""
        return [
            {
                "batch_name": str(r["batch_name"] or ""),
                "id": int(r["id"]),
                "batch_id": int(r["batch_id"]),
                "version_no": int(r["version_no"]),
                "kind": str(r["kind"]),
                "reason": r["reason"],
                "created_by": r["created_by"],
                "created_at": str(r["created_at"]),
                "recorded_date": r["recorded_date"],
                "status": str(r["status"]),
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, v.id, v.batch_id, "
                "v.version_no, v.kind, v.reason, v.created_by, "
                "v.created_at, v.recorded_date, v.status "
                "FROM delivery_versions v "
                "LEFT JOIN batches b ON b.id = v.batch_id "
                "ORDER BY v.id DESC"
            )
        ]

    def list_all_deliveries4046(self) -> list[AllDeliveryRow4046]:
        """Every delivered file across batches, newest first, with
        its batch name and version kind, status, and reason."""
        return [
            {
                "batch_name": str(r["batch_name"] or ""),
                "id": int(r["id"]),
                "batch_id": int(r["batch_id"]),
                "format": str(r["format"]),
                "filename": str(r["filename"]),
                "sha256": str(r["sha256"]),
                "delivered_count": int(r["delivered_count"]),
                "excluded_count": int(r["excluded_count"]),
                "note": r["note"],
                "created_by": r["created_by"],
                "created_at": str(r["created_at"]),
                "recorded_date": r["recorded_date"],
                "supersedes_id": r["supersedes_id"],
                "version_no": r["version_no"],
                "version_kind": str(r["version_kind"] or ""),
                "version_status": str(r["version_status"] or ""),
                "version_reason": r["version_reason"],
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, d.id, d.batch_id, "
                "d.format, d.filename, d.sha256, d.delivered_count, "
                "d.excluded_count, d.note, d.created_by, "
                "d.created_at, d.recorded_date, d.supersedes_id, "
                "d.version_no, v.kind AS version_kind, "
                "v.status AS version_status, "
                "v.reason AS version_reason "
                "FROM deliveries d "
                "LEFT JOIN batches b ON b.id = d.batch_id "
                "LEFT JOIN delivery_versions v ON v.id = d.version_id "
                "ORDER BY d.id DESC"
            )
        ]

    def get_delivery(self, delivery_id: int) -> DeliveryContentRow | None:
        row = self.db.execute(
            "SELECT * FROM deliveries WHERE id = ?", (delivery_id,)
        ).fetchone()
        return delivery_content_row(row) if row else None

    # ------------------------------------------- final corrections
    # Owner: the QA lead, on a new fact with a written reason. The
    # previous decision row is snapshotted whole so withdrawing the
    # correction restores it exactly; the corrected version's files
    # stay on record, marked withdrawn.
