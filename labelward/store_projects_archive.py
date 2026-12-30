"""Year archives: bundling a year, verifying its bundle,
and changing its retention."""

import json
import os
import sqlite3
import threading
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING

from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    check_no_control_chars,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract
from .store_projects_archive_types import (
    ArchiveCheck,
    ArchiveFileEntry,
    ArchiveRow,
    TombstoneRow,
    _archive_row,
    _tombstone_row,
)

if TYPE_CHECKING:
    from .store_backup_restore import DeliveryFact
    from .store_delivery_types import DeliveryContentRow
    from .store_periods_issue_types import IssuedPeriodRow


class StoreProjectsArchiveMixin(StoreContract):
    path: str
    _archive_lock: threading.Lock

    if TYPE_CHECKING:
        # Provided by Store and sibling store mixins in the Store MRO.
        def _immediate(self, what: str) -> AbstractContextManager[None]: ...

        def _require_actor_reason(
            self, actor: str | None, reason: str | None, action: str
        ) -> None: ...

        def _latest_issued(
            self, level: str, period_start: str
        ) -> IssuedPeriodRow | None: ...

        def get_delivery(self, delivery_id: int) -> DeliveryContentRow | None: ...

        @staticmethod
        def _file_sha256(path: str) -> str: ...

        @staticmethod
        def _ro_uri(path: str) -> str: ...

        @classmethod
        def _backup_facts(
            cls, conn: sqlite3.Connection
        ) -> tuple[dict[str, int | None], list[DeliveryFact]]: ...

    def list_archives(self) -> list[ArchiveRow]:
        return [
            _archive_row(r)
            for r in self.db.execute("SELECT * FROM archives ORDER BY id")
        ]

    def list_tombstones(self) -> list[TombstoneRow]:
        return [
            _tombstone_row(r)
            for r in self.db.execute("SELECT * FROM tombstones ORDER BY id")
        ]

    def list_year_archive_decision_events(self) -> list[EventRow]:
        """Every year-archive decision event, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('year-archived', 'archive-retention-changed', "
                "'archive-drill', 'year-deleted') "
                "ORDER BY id DESC"
            )
        ]

    def _archive_row(self, archive_id: int | None) -> ArchiveRow | None:
        row = self.db.execute(
            "SELECT * FROM archives WHERE id = ?", (archive_id,)
        ).fetchone()
        return _archive_row(row) if row else None

    def archive_year(
        self,
        period: str | None,
        folder: str | None,
        retention_until: str | None,
        actor: str | None,
        note: str | None = None,
    ) -> ArchiveRow:
        check_no_control_chars(period or "", "fiscal year")
        check_no_control_chars(folder or "", "archive folder")
        check_no_control_chars(actor or "", "who archives the year")
        check_no_control_chars(note or "", "archive note", allow_newlines=True)
        period = (period or "").strip()
        folder = (folder or "").strip()
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("name who archives the year; nothing was archived")
        if not folder:
            raise StoreError("choose the archive folder by name; nothing was archived")
        retention = recorded_date(retention_until, "retention until date")
        if retention is None:
            raise StoreError(
                "name the retention: keep the archive until a date "
                "you choose; nothing is preselected and nothing "
                "was archived"
            )
        if not self._archive_lock.acquire(blocking=False):
            raise StoreError(
                "another archive is being written right now; "
                "nothing was archived by this attempt. Wait for "
                "it to finish, then archive again if you still "
                "want a new version"
            )
        try:
            return self._archive_year_locked(period, folder, retention, actor, note)
        except StoreError:
            raise
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(
                f"archiving {period} did not finish ({exc}); "
                "check the Periods page before trying again. A "
                f"partial bundle may stay in {folder} for "
                "inspection and nothing was deleted"
            ) from None
        finally:
            self._archive_lock.release()

    def _archive_year_locked(
        self,
        period: str,
        folder: str,
        retention: str,
        actor: str,
        note: str | None,
    ) -> ArchiveRow:
        if self.fiscal_start_month() is None:
            raise StoreError(
                f"fiscal year {period} is not issued (no fiscal "
                "calendar is chosen yet); archive only an issued "
                "year. Nothing was archived"
            )
        start, end, _children = self._period_bounds("year", period)
        issued = self._latest_issued("year", start)
        if issued is None:
            raise StoreError(
                f"fiscal year {period} is not issued; archive only "
                "an issued year. Nothing was archived"
            )
        version_no = 1 + max(
            [a["version_no"] for a in self.list_archives() if a["period"] == period],
            default=0,
        )
        bundle = os.path.join(folder, f"labelward-archive-{period}-v{version_no}")
        # Claim the bundle folder atomically: a concurrent archive
        # (another program on the same database/folder) that claimed
        # it first wins, and this attempt is refused by name instead
        # of a raw FileExistsError or an overwrite.
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            raise StoreError(
                f"the archive folder {folder} could not be used "
                f"({exc}); nothing was archived"
            ) from None
        try:
            os.makedirs(bundle)
        except FileExistsError:
            raise StoreError(
                f"archive bundle {bundle} already exists; it is "
                "not overwritten. Choose another folder or archive "
                "a new version after moving it. Nothing was archived"
            ) from None
        except OSError as exc:
            raise StoreError(
                f"the archive bundle {bundle} could not be created "
                f"({exc}); nothing was archived"
            ) from None
        files: list[ArchiveFileEntry] = []

        def write_file(name: str, content: bytes) -> None:
            path = os.path.join(bundle, name)
            with open(path, "wb") as handle:
                handle.write(content)
            files.append(
                {
                    "path": name,
                    "sha256": self._file_sha256(path),
                    "size_bytes": os.path.getsize(path),
                }
            )

        with self._lock:
            dest = sqlite3.connect(os.path.join(bundle, "database.sqlite3"))
            try:
                self.db.backup(dest)
            finally:
                dest.close()
        db_path = os.path.join(bundle, "database.sqlite3")
        files.append(
            {
                "path": "database.sqlite3",
                "sha256": self._file_sha256(db_path),
                "size_bytes": os.path.getsize(db_path),
            }
        )
        for report in self.list_issued_periods():
            if start <= report["period_start"] and report["period_end"] <= end:
                base = (
                    f"period-{report['level']}-"
                    f"{report['period_start'][:7]}"
                    f"-v{report['version_no']}"
                )
                write_file(base + ".md", report["report_md"])
                write_file(base + ".json", report["report_json"])
        for batch in self.list_batches():
            created = batch.get("recorded_date") or (batch["created_at"] or "")[:10]
            if not (start <= created <= end):
                continue
            for delivery in self.list_deliveries(batch["id"]):
                full = self.get_delivery(delivery["id"])
                if full is None:
                    raise StoreError(
                        f"delivery {delivery['id']} is no longer "
                        "recorded; the year was not archived and "
                        "nothing was deleted"
                    )
                safe = os.path.basename(full["filename"]) or "delivery"
                write_file(f"delivery-{full['id']}-{safe}", full["content"])
        counts, _deliveries = self._backup_facts(self.db)
        totals: dict[str, object] = {
            k: v for k, v in issued["totals"].items() if k != "corrections"
        }
        note_text = (note or "").strip() or None
        manifest: dict[str, object] = {
            "period": period,
            "period_start": start,
            "period_end": end,
            "fiscal_start_month": self.fiscal_start_month(),
            "issued_year_version": issued["version_no"],
            "retention_until": retention,
            "created_by": actor,
            "created_at": now_iso(),
            "note": note_text,
            "totals": totals,
            "counts": counts,
            "files": files,
            "not_included": (
                "image files behind URLs/references and copies "
                "already handed out are not in this archive"
            ),
        }
        manifest_path = os.path.join(bundle, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, default=str)
            handle.write("\n")
        manifest_sha = self._file_sha256(manifest_path)
        check = self._verify_archive_bundle(bundle)
        if not check["ok"]:
            raise StoreError(
                "archive failed verification and the year is NOT "
                "marked archived: "
                + "; ".join(check["errors"])
                + f". The unverified bundle stays at {bundle} "
                "for inspection; nothing was deleted"
            )
        with self._immediate("archiving the year"):
            clash = self.db.execute(
                "SELECT id FROM archives WHERE period = ? AND version_no = ?",
                (period, version_no),
            ).fetchone()
            if clash:
                raise StoreError(
                    f"fiscal year {period} archive v{version_no} "
                    "was already recorded by a concurrent archive; "
                    f"this bundle at {bundle} is not marked "
                    "archived and nothing was overwritten"
                )
            cur = self.db.execute(
                "INSERT INTO archives (period, period_start, "
                "period_end, version_no, path, manifest_sha256, "
                "retention_until, note, created_by, created_at, "
                "verified_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    period,
                    start,
                    end,
                    version_no,
                    os.path.abspath(bundle),
                    manifest_sha,
                    retention,
                    note_text,
                    actor,
                    now_iso(),
                    now_iso(),
                ),
            )
            archive_id = cur.lastrowid
            self._event(
                None,
                None,
                "year-archived",
                actor,
                f"{period} v{version_no} at {bundle} "
                f"manifest {manifest_sha} retention until "
                f"{retention}",
            )
            recorded = self._archive_row(archive_id)
            if recorded is None:
                raise StoreError(
                    f"fiscal year {period} archive v{version_no} "
                    "is no longer recorded; check the Periods page "
                    "before trying again. Nothing was deleted"
                )
            return recorded

    def _verify_archive_bundle(self, bundle: str) -> ArchiveCheck:
        errors: list[str] = []
        manifest: dict[str, object] | None = None
        manifest_path = os.path.join(bundle, "manifest.json")
        if not os.path.isfile(manifest_path):
            return {
                "ok": False,
                "errors": [f"manifest.json not found in {bundle}"],
                "manifest": None,
            }
        try:
            with open(manifest_path, encoding="utf-8") as handle:
                loaded: object = json.load(handle)
        except (OSError, ValueError) as exc:
            return {
                "ok": False,
                "errors": [f"manifest.json is not readable: {exc}"],
                "manifest": None,
            }
        if not isinstance(loaded, dict) or not loaded:
            return {
                "ok": False,
                "errors": [
                    "manifest.json is empty or not a JSON object; nothing was verified"
                ],
                "manifest": None,
            }
        manifest = loaded
        raw_files = manifest.get("files")
        files: list[object] = raw_files if isinstance(raw_files, list) else []
        if not files:
            errors.append("manifest.json names no files")
        for entry in files:
            if not isinstance(entry, dict):
                errors.append("manifest.json file entry is not an object")
                continue
            raw_path = entry.get("path")
            entry_path = raw_path if isinstance(raw_path, str) else ""
            path = os.path.join(bundle, entry_path)
            if not os.path.isfile(path):
                errors.append(f"{raw_path} is missing")
                continue
            actual = self._file_sha256(path)
            if actual != entry.get("sha256"):
                errors.append(
                    f"{entry_path} hash mismatch: manifest says "
                    f"{entry.get('sha256')}, file hashes to {actual}"
                )
            if os.path.getsize(path) != entry.get("size_bytes"):
                errors.append(
                    f"{entry_path} size mismatch: manifest says "
                    f"{entry.get('size_bytes')} bytes, file is "
                    f"{os.path.getsize(path)} bytes"
                )
        db_path = os.path.join(bundle, "database.sqlite3")
        if os.path.isfile(db_path):
            try:
                conn = sqlite3.connect(self._ro_uri(db_path), uri=True)
                conn.row_factory = sqlite3.Row
                try:
                    integrity = [
                        str(r[0]) for r in conn.execute("PRAGMA integrity_check")
                    ]
                    if integrity != ["ok"]:
                        errors.append(
                            "database.sqlite3 integrity_check "
                            "failed: " + "; ".join(integrity[:5])
                        )
                    counts, _d = self._backup_facts(conn)
                    raw_counts = manifest.get("counts")
                    manifest_counts: dict[str, object] = (
                        raw_counts if isinstance(raw_counts, dict) else {}
                    )
                    if not manifest_counts:
                        errors.append("manifest.json counts are missing")
                    for table, expected in manifest_counts.items():
                        if counts.get(table) != expected:
                            errors.append(
                                f"database.sqlite3 count mismatch "
                                f"for {table}: manifest says "
                                f"{expected}, archive holds "
                                f"{counts.get(table)}"
                            )
                finally:
                    conn.close()
            except sqlite3.Error as exc:
                errors.append(f"database.sqlite3 is not readable: {exc}")
        return {"ok": not errors, "errors": errors, "manifest": manifest}

    def change_archive_retention(
        self,
        archive_id: int,
        retention_until: str | None,
        actor: str | None,
        reason: str | None,
    ) -> ArchiveRow:
        self._require_actor_reason(actor, reason, "changes retention")
        archive = self._archive_row(archive_id)
        if archive is None:
            raise StoreError("that archive does not exist; nothing was changed")
        retention = recorded_date(retention_until, "retention until date")
        if retention is None:
            raise StoreError("name the new retention date; nothing was changed")
        with self._lock, self.db:
            self.db.execute(
                "UPDATE archives SET retention_until = ? WHERE id = ?",
                (retention, archive_id),
            )
            self._event(
                None,
                None,
                "archive-retention-changed",
                actor,
                f"{archive['period']} retention "
                f"{archive['retention_until']} -> {retention}: "
                f"{(reason or '').strip()}",
            )
        recorded = self._archive_row(archive_id)
        if recorded is None:
            raise StoreError("that archive is no longer recorded; nothing was changed")
        return recorded
