"""Backup restore; verification in store_backup_verify.py.

Behavior unchanged. Types are re-exported here so existing imports
keep working.
"""

import contextlib
import datetime
import json
import os
import sqlite3
import tempfile

from .store_backup_types import (
    BackupManifest,
    DeliveryFact,
    RestoreResult,
    VerifyResult,
)
from .store_backup_verify import StoreBackupVerifyMixin
from .store_common import StoreError, check_no_control_chars, now_iso
from .store_contract import StoreContract

__all__ = [
    "BackupManifest",
    "DeliveryFact",
    "RestoreResult",
    "StoreBackupRestoreMixin",
    "VerifyResult",
]


class StoreBackupRestoreMixin(StoreBackupVerifyMixin, StoreContract):
    # Provided by the host store class this mixin is combined into.
    path: str

    # The host-provided _file_sha256, _ro_uri, and _backup_facts
    # type stubs are declared once on StoreBackupVerifyMixin and
    # inherited here.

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
        # Unique temp name beside the target: a leftover partial
        # from an interrupted restore, or a second restore running
        # at the same time, is never overwritten or read as ours.
        temp_fd, temp_path = tempfile.mkstemp(
            dir=directory,
            prefix=os.path.basename(target_abs) + ".restore-partial-",
            suffix=".sqlite3",
        )
        os.close(temp_fd)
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
