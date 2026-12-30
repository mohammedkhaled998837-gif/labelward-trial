"""Backup verify/restore methods split from store_backup.py; behavior unchanged."""

import contextlib
import datetime
import hashlib
import json
import os
import sqlite3
from typing import TYPE_CHECKING, TypedDict

from .store_common import StoreError, check_no_control_chars, now_iso
from .store_contract import StoreContract


class DeliveryFact(TypedDict):
    """One delivery row read from a backup database."""

    id: int
    batch_id: int
    batch_name: str | None
    format: str
    filename: str
    sha256: str
    version_no: int
    version_status: str | None


class _VerifyBase(TypedDict):
    ok: bool
    errors: list[str]
    backup_path: str
    counts: dict[str, int | None]
    deliveries: list[DeliveryFact]
    schema_version: int | None
    sha256: str | None
    size_bytes: int | None
    manifest: object


class VerifyResult(_VerifyBase, total=False):
    """What verify_backup reports; manifest_path only when one was read."""

    manifest_path: str


class RestoreResult(TypedDict):
    """What restore_backup reports after writing the separate copy."""

    target_path: str
    pre_restore_snapshot: str | None
    counts: dict[str, int | None]
    deliveries: list[DeliveryFact]
    sha256: str | None


class _ManifestBase(TypedDict):
    created_at: str
    created_by: str | None
    schema_version: int
    database_file: str
    backup_file: str
    backup_path: str
    sha256: str
    size_bytes: int
    counts: dict[str, int | None]
    deliveries: list[DeliveryFact]
    not_included: str


class BackupManifest(_ManifestBase, total=False):
    """The manifest written beside a backup; snapshots name no manifest."""

    manifest_path: str


class StoreBackupRestoreMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.
    path: str
    SCHEMA_VERSION: int
    BACKUP_TABLES: tuple[str, ...]

    if TYPE_CHECKING:

        @staticmethod
        def _file_sha256(path: str) -> str: ...

        @staticmethod
        def _ro_uri(path: str) -> str: ...

        @classmethod
        def _backup_facts(
            cls, conn: sqlite3.Connection
        ) -> tuple[dict[str, int | None], list[DeliveryFact]]: ...

    def verify_backup(
        self,
        backup_path: str,
        manifest_path: str | None = None,
        _skip_manifest: bool = False,
    ) -> VerifyResult:
        check_no_control_chars(str(backup_path or ""), "backup path")
        check_no_control_chars(str(manifest_path or ""), "manifest path")
        errors: list[str] = []
        result: VerifyResult = {
            "ok": False,
            "errors": errors,
            "backup_path": os.path.abspath(str(backup_path)),
            "counts": {},
            "deliveries": [],
            "schema_version": None,
            "sha256": None,
            "size_bytes": None,
            "manifest": None,
        }
        if not os.path.isfile(str(backup_path)):
            errors.append(f"backup file not found: {backup_path}")
            return result
        result["size_bytes"] = os.path.getsize(str(backup_path))
        result["sha256"] = self._file_sha256(str(backup_path))
        manifest: dict[str, object] | None = None
        if not _skip_manifest:
            candidate = manifest_path or (
                str(backup_path)[: -len(".sqlite3")] + ".manifest.json"
                if str(backup_path).endswith(".sqlite3")
                else None
            )
            if candidate and os.path.isfile(candidate):
                try:
                    with open(candidate, encoding="utf-8") as handle:
                        loaded: object = json.load(handle)
                    result["manifest"] = loaded
                    result["manifest_path"] = os.path.abspath(candidate)
                    if isinstance(loaded, dict) and loaded:
                        manifest = loaded
                    else:
                        # An empty/null/non-object manifest must not
                        # skip the hash, count, delivery, and schema
                        # checks by being falsy.
                        errors.append(
                            "manifest is empty or not a JSON object; "
                            "counts and hash cannot be checked "
                            "against the backup record"
                        )
                except (OSError, ValueError) as exc:
                    errors.append(f"manifest is not readable JSON: {exc}")
            else:
                errors.append(
                    "no manifest beside this backup; counts and hash "
                    "cannot be checked against the backup record"
                )
        if isinstance(manifest, dict) and manifest:
            if manifest.get("sha256") != result["sha256"]:
                errors.append(
                    "backup hash mismatch: manifest says "
                    f"{manifest.get('sha256')}, file hashes to "
                    f"{result['sha256']}; refusing to trust it"
                )
            if manifest.get("size_bytes") != result["size_bytes"]:
                errors.append(
                    "backup size mismatch: manifest says "
                    f"{manifest.get('size_bytes')} bytes, file is "
                    f"{result['size_bytes']} bytes"
                )
        try:
            conn = sqlite3.connect(self._ro_uri(backup_path), uri=True)
            conn.row_factory = sqlite3.Row
            try:
                version = conn.execute("PRAGMA user_version").fetchone()[0]
                result["schema_version"] = version
                if version > self.SCHEMA_VERSION:
                    errors.append(
                        f"backup schema version {version} is newer than "
                        f"this program's schema version "
                        f"{self.SCHEMA_VERSION}; refusing to open it"
                    )
                integrity = [r[0] for r in conn.execute("PRAGMA integrity_check")]
                if integrity != ["ok"]:
                    errors.append("integrity_check failed: " + "; ".join(integrity[:5]))
                fk = conn.execute("PRAGMA foreign_key_check").fetchall()
                if fk:
                    errors.append(
                        f"foreign_key_check found {len(fk)} broken reference(s)"
                    )
                counts, deliveries = self._backup_facts(conn)
                result["counts"] = counts
                result["deliveries"] = deliveries
                missing = [t for t, n in counts.items() if n is None]
                if missing:
                    errors.append("backup is missing table(s): " + ", ".join(missing))
                for (table,) in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"
                ):
                    if table not in self.BACKUP_TABLES:
                        errors.append(
                            f"backup holds unknown table {table}; "
                            "it is not part of a Labelward backup"
                        )
                # Delivery content must hash to its recorded SHA-256.
                try:
                    for row in conn.execute(
                        "SELECT id, filename, content, sha256 "
                        "FROM deliveries ORDER BY id"
                    ):
                        if not isinstance(row["content"], bytes):
                            errors.append(
                                f"delivery #{row['id']} "
                                f"({row['filename']}) content is "
                                f"{type(row['content']).__name__}, "
                                "not the stored file bytes"
                            )
                            continue
                        actual = hashlib.sha256(row["content"]).hexdigest()
                        if actual != row["sha256"]:
                            errors.append(
                                f"delivery #{row['id']} "
                                f"({row['filename']}) content hash "
                                f"{actual} does not match its recorded "
                                f"hash {row['sha256']}"
                            )
                except sqlite3.Error as exc:
                    errors.append(f"deliveries cannot be read: {exc}")
            finally:
                conn.close()
        except sqlite3.Error as exc:
            errors.append(f"backup is not a readable SQLite database: {exc}")
        if isinstance(manifest, dict) and manifest and result["counts"]:
            # The manifest must be complete, not merely consistent
            # where present: an edited manifest that drops counts,
            # invents deliveries, or claims another schema is refused.
            if manifest.get("schema_version") != result["schema_version"]:
                errors.append(
                    "manifest schema_version "
                    f"{manifest.get('schema_version')} does not match "
                    f"backup schema version {result['schema_version']}"
                )
            manifest_counts = manifest.get("counts")
            if not isinstance(manifest_counts, dict):
                errors.append("manifest counts are missing")
                manifest_counts = {}
            for table in self.BACKUP_TABLES:
                if table not in manifest_counts:
                    errors.append(f"manifest counts missing table {table}")
                elif not isinstance(manifest_counts[table], int) or isinstance(
                    manifest_counts[table], bool
                ):
                    errors.append(
                        f"manifest count for {table} is "
                        f"{manifest_counts[table]!r}, not a whole "
                        "number of rows"
                    )
                elif result["counts"].get(table) != manifest_counts[table]:
                    errors.append(
                        f"count mismatch for {table}: manifest says "
                        f"{manifest_counts[table]}, backup holds "
                        f"{result['counts'].get(table)}"
                    )
            for table in manifest_counts:
                if table not in self.BACKUP_TABLES:
                    errors.append(f"manifest counts name unknown table {table}")
            manifest_deliveries = {}
            raw_deliveries = manifest.get("deliveries")
            if not isinstance(raw_deliveries, list):
                errors.append("manifest deliveries are missing")
                raw_deliveries = []
            for entry in raw_deliveries:
                if not isinstance(entry, dict) or "id" not in entry:
                    errors.append("manifest delivery entry has no id")
                    continue
                if not isinstance(entry["id"], int) or isinstance(entry["id"], bool):
                    errors.append(
                        f"manifest delivery id {entry['id']!r} is not a whole number"
                    )
                    continue
                if not isinstance(entry.get("sha256"), str):
                    errors.append(
                        f"manifest delivery #{entry['id']} hash is missing or not text"
                    )
                    continue
                if entry["id"] in manifest_deliveries:
                    errors.append(
                        f"manifest names delivery #{entry['id']} more than once"
                    )
                    continue
                manifest_deliveries[entry["id"]] = entry["sha256"]
            backup_ids = {d["id"] for d in result["deliveries"]}
            for delivery_id in sorted(set(manifest_deliveries) - backup_ids, key=str):
                errors.append(
                    f"manifest names delivery #{delivery_id} that "
                    "the backup does not hold"
                )
            for delivery in result["deliveries"]:
                if delivery["id"] not in manifest_deliveries:
                    errors.append(f"manifest does not name delivery #{delivery['id']}")
                elif manifest_deliveries[delivery["id"]] != delivery["sha256"]:
                    errors.append(
                        f"delivery #{delivery['id']} hash differs from the manifest"
                    )
        result["ok"] = not errors
        return result

    def restore_backup(
        self,
        backup_path: str,
        target_path: str | None = None,
        manifest_path: str | None = None,
        confirm_overwrite: bool = False,
        actor: str | None = None,
    ) -> RestoreResult:
        check_no_control_chars(str(backup_path or ""), "backup path")
        check_no_control_chars(str(manifest_path or ""), "manifest path")
        check_no_control_chars(str(target_path or ""), "restore target path")
        check_no_control_chars(actor or "", "who restores this backup")
        verified = self.verify_backup(backup_path, manifest_path)
        if not verified["ok"]:
            raise StoreError(
                "restore refused; the backup did not verify: "
                + "; ".join(verified["errors"])
            )
        if not target_path:
            target_path = (
                str(backup_path)[: -len(".sqlite3")] + "-restored.sqlite3"
                if str(backup_path).endswith(".sqlite3")
                else str(backup_path) + "-restored.sqlite3"
            )
        target_abs = os.path.abspath(str(target_path))
        live_abs = os.path.abspath(str(self.path)) if self.path != ":memory:" else None
        if live_abs and target_abs == live_abs:
            raise StoreError(
                "restore over the live database is refused while the "
                "program is running: restore to a separate copy, stop "
                "the program, then start it with LABELWARD_DB set to "
                "the restored copy. The current database stays "
                "untouched, so pointing back at it undoes the restore"
            )
        if os.path.abspath(str(backup_path)) == target_abs:
            raise StoreError(
                "restore target is the backup itself; choose a separate copy path"
            )
        snapshot_path = None
        if os.path.exists(target_abs):
            if not confirm_overwrite:
                raise StoreError(
                    f"restore target {target_abs} already exists; "
                    "confirm explicitly to replace it — a pre-restore "
                    "snapshot of it is kept first, so the restore "
                    "can be undone"
                )
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime(
                "%Y%m%d-%H%M%S"
            )
            snapshot_path = target_abs + f".pre-restore-{stamp}.sqlite3"
            suffix = 2
            while os.path.exists(snapshot_path):
                snapshot_path = target_abs + f".pre-restore-{stamp}-{suffix}.sqlite3"
                suffix += 1
            try:
                source = sqlite3.connect(self._ro_uri(target_abs), uri=True)
                try:
                    dest = sqlite3.connect(snapshot_path)
                    try:
                        source.backup(dest)
                    finally:
                        dest.close()
                finally:
                    source.close()
                # Manifest for the snapshot so it can itself be restored.
                snap_conn = sqlite3.connect(self._ro_uri(snapshot_path), uri=True)
                snap_conn.row_factory = sqlite3.Row
                try:
                    counts, deliveries = self._backup_facts(snap_conn)
                    version = int(
                        snap_conn.execute("PRAGMA user_version").fetchone()[0]
                    )
                finally:
                    snap_conn.close()
                snap_manifest: BackupManifest = {
                    "created_at": now_iso(),
                    "created_by": actor,
                    "schema_version": version,
                    "database_file": os.path.basename(target_abs),
                    "backup_file": os.path.basename(snapshot_path),
                    "backup_path": snapshot_path,
                    "sha256": self._file_sha256(snapshot_path),
                    "size_bytes": os.path.getsize(snapshot_path),
                    "counts": counts,
                    "deliveries": deliveries,
                    "not_included": (
                        "image files behind URLs/references and copies "
                        "already handed out are not in this backup"
                    ),
                }
                with open(
                    snapshot_path[: -len(".sqlite3")] + ".manifest.json",
                    "w",
                    encoding="utf-8",
                ) as handle:
                    json.dump(snap_manifest, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
            except (sqlite3.Error, OSError) as exc:
                # An existing target that is not a database (a wrong
                # file picked by name) cannot be snapshotted, so the
                # restore must refuse by name instead of crashing:
                # park any partial snapshot so it is never mistaken
                # for a kept one, and leave the target untouched.
                for partial in (
                    snapshot_path,
                    snapshot_path[: -len(".sqlite3")] + ".manifest.json",
                ):
                    with contextlib.suppress(OSError):
                        os.replace(partial, partial + ".failed")
                if isinstance(exc, sqlite3.Error):
                    raise StoreError(
                        f"restore refused: the existing target "
                        f"{target_abs} is not a readable SQLite "
                        f"database ({exc}), so no pre-restore "
                        "snapshot of it can be kept; nothing was "
                        "restored and the target is unchanged — "
                        "choose a different target path, or move "
                        "that file aside yourself and restore again"
                    ) from None
                raise StoreError(
                    f"restore refused: the pre-restore snapshot of "
                    f"{target_abs} could not be written ({exc}); "
                    "nothing was restored and the target is unchanged"
                ) from None
        directory = os.path.dirname(target_abs)
        os.makedirs(directory, exist_ok=True)
        temp_path = target_abs + ".restore-partial"
        try:
            source = sqlite3.connect(self._ro_uri(backup_path), uri=True)
            try:
                dest = sqlite3.connect(temp_path)
                try:
                    source.backup(dest)
                finally:
                    dest.close()
            finally:
                source.close()
            check = self.verify_backup(temp_path, _skip_manifest=True)
            if not check["ok"]:
                raise StoreError(
                    "restored copy failed verification and was not "
                    "kept: " + "; ".join(check["errors"])
                )
            # A stale -wal/-shm/-journal beside the target belongs to
            # the file being replaced. Left in place it would replay
            # over the restored copy on next open and silently undo
            # the restore, so move each sidecar aside (kept, under a
            # name SQLite will not replay) before replacing. If a
            # sidecar cannot move, the target is still in use: refuse
            # by name and change nothing.
            moved_sidecars: list[tuple[str, str]] = []
            try:
                for sidecar_suffix in ("-wal", "-shm", "-journal"):
                    sidecar = target_abs + sidecar_suffix
                    if not os.path.exists(sidecar):
                        continue
                    aside = target_abs + ".pre-restore-stale" + sidecar_suffix
                    counter = 2
                    while os.path.exists(aside):
                        aside = (
                            target_abs
                            + f".pre-restore-stale-{counter}"
                            + sidecar_suffix
                        )
                        counter += 1
                    os.replace(sidecar, aside)
                    moved_sidecars.append((sidecar, aside))
                os.replace(temp_path, target_abs)
            except OSError as exc:
                for sidecar, aside in moved_sidecars:
                    if os.path.exists(aside) and not os.path.exists(sidecar):
                        os.replace(aside, sidecar)
                raise StoreError(
                    f"restore target {target_abs} could not be replaced "
                    f"({exc}); it may still be open in another program "
                    "— stop that program and restore again. Nothing "
                    "was restored and the target is untouched"
                ) from exc
        except Exception:
            if os.path.exists(temp_path):
                os.replace(temp_path, temp_path + ".failed")
            raise
        self._event(
            None,
            None,
            "backup-restored",
            actor,
            f"{backup_path} restored to {target_abs}"
            + (f"; pre-restore snapshot {snapshot_path}" if snapshot_path else ""),
        )
        self.db.commit()
        return {
            "target_path": target_abs,
            "pre_restore_snapshot": snapshot_path,
            "counts": verified["counts"],
            "deliveries": verified["deliveries"],
            "sha256": verified["sha256"],
        }
