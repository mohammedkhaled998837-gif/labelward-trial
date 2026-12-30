"""Domain methods split from store.py; behavior unchanged."""

import contextlib
import datetime
import hashlib
import json
import os
import sqlite3
import urllib.parse
from typing import TypedDict

from .store_admin_types import EventRow, event_row
from .store_backup_restore import (
    BackupManifest,
    DeliveryFact,
    StoreBackupRestoreMixin,
)
from .store_common import StoreError, check_no_control_chars, now_iso
from .store_contract import StoreContract


class BackupEntry(TypedDict):
    """One row of list_backups."""

    backup_path: str
    backup_file: str
    size_bytes: int
    manifest_path: str | None
    manifest: dict[str, object] | None


class StoreBackupMixin(StoreBackupRestoreMixin, StoreContract):
    # Provided by the host store class this mixin is combined into.
    # ------------------------------------------------------- backup/restore
    # SQLite backup API / VACUUM INTO, integrity and foreign-key
    # checks: https://www.sqlite.org/backup.html ,
    # https://www.sqlite.org/lang_vacuum.html ,
    # https://www.sqlite.org/pragma.html#pragma_integrity_check ,
    # https://www.sqlite.org/pragma.html#pragma_foreign_key_check .
    # A backup is a consistent copy plus a manifest the lead can
    # verify against; restore writes a separate copy and never
    # overwrites the live database while the program is running.

    @staticmethod
    def _file_sha256(path: str) -> str:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _ro_uri(path: str) -> str:
        # Quote the path: an unquoted ? or # in a filename would
        # make SQLite open (and create) a different file.
        return "file:" + urllib.parse.quote(os.path.abspath(str(path))) + "?mode=ro"

    @classmethod
    def _backup_facts(
        cls, conn: sqlite3.Connection
    ) -> tuple[dict[str, int | None], list[DeliveryFact]]:
        counts: dict[str, int | None] = {}
        for table in cls.BACKUP_TABLES:
            try:
                counts[table] = int(
                    conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                )
            except sqlite3.Error:
                counts[table] = None
        deliveries: list[DeliveryFact] = []
        try:
            for row in conn.execute(
                "SELECT d.id, d.batch_id, b.name AS batch_name, "
                "d.format, d.filename, d.sha256, d.version_no, "
                "v.status AS version_status FROM deliveries d "
                "LEFT JOIN batches b ON b.id = d.batch_id "
                "LEFT JOIN delivery_versions v ON v.id = d.version_id "
                "ORDER BY d.id"
            ):
                batch_name = row["batch_name"]
                version_status = row["version_status"]
                deliveries.append(
                    DeliveryFact(
                        id=int(row["id"]),
                        batch_id=int(row["batch_id"]),
                        batch_name=batch_name if isinstance(batch_name, str) else None,
                        format=str(row["format"]),
                        filename=str(row["filename"]),
                        sha256=str(row["sha256"]),
                        version_no=int(row["version_no"]),
                        version_status=version_status
                        if isinstance(version_status, str)
                        else None,
                    )
                )
        except sqlite3.Error:
            deliveries = []
        return counts, deliveries

    def create_backup(
        self, folder: str, created_by: str | None = None
    ) -> BackupManifest:
        check_no_control_chars(folder or "", "backup folder")
        check_no_control_chars(created_by or "", "who creates the backup")
        folder = (folder or "").strip()
        if not folder:
            raise StoreError("choose the backup folder by name; nothing was written")
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            raise StoreError(
                f"the backup folder {folder} could not be used "
                f"({exc}); nothing was written"
            ) from None
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
        base = f"labelward-backup-{stamp}"
        # Claim the name atomically: concurrent backups in the same
        # second (two tabs, or two programs on one database) each
        # take a distinct .partial with O_EXCL instead of colliding
        # on one temp path and renaming it out from under each other.
        backup_path: str | None = None
        manifest_path: str | None = None
        temp_path: str | None = None
        for suffix in range(1, 10001):
            name = base if suffix == 1 else f"{base}-{suffix}"
            candidate = os.path.join(folder, name + ".sqlite3")
            candidate_manifest = os.path.join(folder, name + ".manifest.json")
            if os.path.exists(candidate) or os.path.exists(candidate_manifest):
                continue
            try:
                fd = os.open(
                    candidate + ".partial", os.O_CREAT | os.O_EXCL | os.O_WRONLY
                )
            except FileExistsError:
                continue
            except OSError as exc:
                raise StoreError(
                    f"the backup file could not be started in "
                    f"{folder} ({exc}); nothing was written"
                ) from None
            os.close(fd)
            backup_path = candidate
            manifest_path = candidate_manifest
            temp_path = candidate + ".partial"
            break
        if backup_path is None or manifest_path is None or temp_path is None:
            raise StoreError(
                f"no free backup name in {folder} for {base}; nothing was written"
            )
        completed = False
        try:
            with self._lock:
                dest = sqlite3.connect(temp_path)
                try:
                    self.db.backup(dest)
                finally:
                    dest.close()
            check = self.verify_backup(
                temp_path, manifest_path=None, _skip_manifest=True
            )
            if not check["ok"]:
                raise StoreError(
                    "backup failed its own integrity check and was not "
                    "kept: " + "; ".join(check["errors"])
                )
            os.replace(temp_path, backup_path)
            counts, deliveries = check["counts"], check["deliveries"]
            manifest: BackupManifest = {
                "created_at": now_iso(),
                "created_by": (created_by or "").strip() or None,
                "schema_version": self.SCHEMA_VERSION,
                "database_file": os.path.basename(str(self.path)),
                "backup_file": os.path.basename(backup_path),
                "backup_path": os.path.abspath(backup_path),
                "manifest_path": os.path.abspath(manifest_path),
                "sha256": self._file_sha256(backup_path),
                "size_bytes": os.path.getsize(backup_path),
                "counts": counts,
                "deliveries": deliveries,
                "not_included": (
                    "image files behind URLs/references and copies "
                    "already handed out are not in this backup; they "
                    "live wherever the lead put them"
                ),
            }
            temp_manifest = manifest_path + ".partial"
            with open(temp_manifest, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(temp_manifest, manifest_path)
            completed = True
            with self._lock:
                self._event(
                    None,
                    None,
                    "backup-created",
                    created_by,
                    f"{manifest['backup_file']} sha256 "
                    f"{manifest['sha256']} counts {counts}",
                )
                self.db.commit()
            return manifest
        except StoreError:
            self._park_failed_partials(temp_path, manifest_path)
            raise
        except (sqlite3.Error, OSError) as exc:
            self._park_failed_partials(temp_path, manifest_path)
            if completed:
                raise StoreError(
                    f"the backup files are complete at {backup_path} "
                    f"with manifest {manifest_path}, but recording "
                    f"the backup in the database failed ({exc}); "
                    "verify the backup before relying on it"
                ) from None
            raise StoreError(
                f"the backup was not kept ({exc}); nothing was recorded as backed up"
            ) from None

    @staticmethod
    def _park_failed_partials(temp_path: str, manifest_path: str) -> None:
        for path in (temp_path, manifest_path + ".partial"):
            with contextlib.suppress(OSError):
                os.replace(path, path + ".failed")

    def list_backups(self, folder: str) -> list[BackupEntry]:
        check_no_control_chars(folder or "", "backup folder")
        folder = (folder or "").strip()
        if not folder or not os.path.isdir(folder):
            return []
        found: list[BackupEntry] = []
        try:
            names = sorted(os.listdir(folder), reverse=True)
        except OSError as exc:
            raise StoreError(
                f"the backup folder {folder} could not be listed ({exc})"
            ) from None
        for name in names:
            if not name.endswith(".sqlite3"):
                continue
            path = os.path.join(folder, name)
            # Only a regular file is a backup: a broken link or a
            # folder named like one is not listed (and must not
            # crash the list on getsize).
            if not os.path.isfile(path):
                continue
            manifest_path = path[: -len(".sqlite3")] + ".manifest.json"
            try:
                size_bytes = os.path.getsize(path)
            except OSError:
                continue
            entry: BackupEntry = {
                "backup_path": os.path.abspath(path),
                "backup_file": name,
                "size_bytes": size_bytes,
                "manifest_path": (
                    os.path.abspath(manifest_path)
                    if os.path.exists(manifest_path)
                    else None
                ),
                "manifest": None,
            }
            if entry["manifest_path"]:
                try:
                    with open(manifest_path, encoding="utf-8") as handle:
                        loaded: object = json.load(handle)
                    entry["manifest"] = loaded if isinstance(loaded, dict) else None
                except (OSError, ValueError):
                    entry["manifest"] = None
            found.append(entry)
        return found

    def list_backup_events(self) -> list[EventRow]:
        """Every backup creation/restore, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('backup-created', 'backup-restored') "
                "ORDER BY id DESC"
            )
        ]
