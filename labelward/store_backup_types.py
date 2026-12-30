"""Backup row types shared by verify and restore; behavior unchanged."""

from typing import TypedDict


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
