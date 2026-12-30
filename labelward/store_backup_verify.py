"""Backup verification split from store_backup_restore.py.

Behavior unchanged: manifest, hash, integrity, foreign-key, count,
and delivery-content checks, reported as named errors.
"""

import hashlib
import json
import os
import sqlite3
from typing import TYPE_CHECKING

from .store_backup_types import DeliveryFact, VerifyResult
from .store_common import check_no_control_chars
from .store_contract import StoreContract


class StoreBackupVerifyMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.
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
