"""Verifying a year archive and drilling its restore into a
separate copy."""

import os
import sqlite3
from typing import TYPE_CHECKING

from .store_backup_verify import StoreBackupVerifyMixin
from .store_common import StoreError, check_no_control_chars, now_iso
from .store_contract import StoreContract
from .store_projects_archive_types import (
    ArchiveRow,
    DrillMonth,
    DrillResult,
    VerifyArchiveResult,
)

if TYPE_CHECKING:
    from .store_projects_archive_types import ArchiveCheck


class StoreProjectsArchiveDrillMixin(StoreBackupVerifyMixin, StoreContract):
    path: str

    # The host-provided _file_sha256 and _ro_uri type stubs are
    # declared once on StoreBackupVerifyMixin and inherited here.

    if TYPE_CHECKING:
        # Provided by Store and sibling store mixins in the Store MRO.
        def __init__(self, path: str) -> None: ...

        def close(self) -> None: ...

        def _archive_row(self, archive_id: int | None) -> ArchiveRow | None: ...

        def _verify_archive_bundle(self, bundle: str) -> ArchiveCheck: ...

        def month(self, start: str, end: str) -> DrillMonth: ...

    def verify_archive(self, archive_id: int) -> VerifyArchiveResult:
        archive = self._archive_row(archive_id)
        if archive is None:
            raise StoreError("that archive does not exist; nothing was verified")
        result = self._verify_archive_bundle(archive["path"])
        manifest_path = os.path.join(archive["path"], "manifest.json")
        if os.path.isfile(manifest_path):
            actual = self._file_sha256(manifest_path)
            if actual != archive["manifest_sha256"]:
                result["errors"].append(
                    "manifest.json hash mismatch: archive record "
                    f"says {archive['manifest_sha256']}, file "
                    f"hashes to {actual}"
                )
                result["ok"] = False
        with self._lock, self.db:
            self.db.execute(
                "UPDATE archives SET verified_at = ? WHERE id = ?",
                (now_iso() if result["ok"] else None, archive_id),
            )
        return {**result, "archive": self._archive_row(archive_id)}

    def drill_archive(
        self, archive_id: int, target_path: str | None, actor: str | None
    ) -> DrillResult:
        check_no_control_chars(target_path or "", "drill target")
        check_no_control_chars(actor or "", "who runs the restore drill")
        if not (actor or "").strip():
            raise StoreError("name who runs the restore drill; nothing was done")
        archive = self._archive_row(archive_id)
        if archive is None:
            raise StoreError("that archive does not exist; nothing was done")
        target = os.path.abspath(str(target_path or ""))
        if not target_path:
            raise StoreError(
                "choose where the drill copy goes; the drill "
                "restores to a separate copy, never over live"
            )
        live = os.path.abspath(str(self.path)) if self.path != ":memory:" else None
        if live and target == live:
            raise StoreError(
                "restore drill over the live database is refused: "
                "drill into a separate copy; the live database "
                "stays untouched"
            )
        if os.path.exists(target):
            raise StoreError(
                f"drill target {target} already exists; choose a "
                "new separate copy path so nothing is overwritten"
            )
        check = self.verify_archive(archive_id)
        if not check["ok"]:
            with self._lock, self.db:
                self.db.execute(
                    "UPDATE archives SET drill_at = ?, "
                    "drill_result = 'failed' WHERE id = ?",
                    (now_iso(), archive_id),
                )
            raise StoreError(
                "restore drill refused; the archive did not "
                "verify: " + "; ".join(check["errors"])
            )
        os.makedirs(os.path.dirname(target), exist_ok=True)
        source = sqlite3.connect(
            self._ro_uri(os.path.join(archive["path"], "database.sqlite3")), uri=True
        )
        try:
            dest = sqlite3.connect(target)
            try:
                source.backup(dest)
            finally:
                dest.close()
        finally:
            source.close()
        drill_store = type(self)(target)
        try:
            month = drill_store.month(archive["period_start"], archive["period_end"])
            totals = month["totals"]
        finally:
            drill_store.close()
        manifest = check["manifest"]
        raw_totals = manifest.get("totals") if manifest is not None else None
        if not isinstance(raw_totals, dict):
            raise StoreError(
                "restore drill refused; the archive manifest "
                "names no totals to regenerate; nothing was done"
            )
        expected: dict[str, object] = raw_totals
        mismatches = [
            f"{key}: archive manifest says {expected.get(key)}, "
            f"drill copy regenerates {totals.get(key)}"
            for key in ("imported", "delivered", "excluded", "unlabeled")
            if expected.get(key) != totals.get(key)
        ]
        ok = not mismatches
        with self._lock, self.db:
            self.db.execute(
                "UPDATE archives SET drill_at = ?, drill_result = ? WHERE id = ?",
                (now_iso(), "ok" if ok else "failed", archive_id),
            )
            self._event(
                None,
                None,
                "archive-drill",
                actor,
                f"{archive['period']} drill to {target}: "
                + ("ok" if ok else "; ".join(mismatches)),
            )
        return {
            "ok": ok,
            "target_path": target,
            "totals": totals,
            "mismatches": mismatches,
            "archive": self._archive_row(archive_id),
        }
