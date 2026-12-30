"""Screen page methods split from web.py; behavior unchanged."""

import csv
import io
import sqlite3
import unicodedata
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..store_backup import BackupEntry
from ..store_backup_restore import DeliveryFact
from ..store_common import Annotation, StoreError, _csv_cell
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class BackupStore(Protocol):
    """The store surface the backup page uses."""

    path: str
    db: sqlite3.Connection
    SCHEMA_VERSION: int

    def _backup_facts(
        self, conn: sqlite3.Connection
    ) -> tuple[dict[str, int | None], list[DeliveryFact]]: ...

    def list_backups(self, folder: str) -> list[BackupEntry]: ...


class BackupPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> BackupStore: ...

    @staticmethod
    def _median_backup_size_bytes(
        entries: list[BackupEntry],
    ) -> Decimal | None:
        """Median backup size over the backups listed in the
        entered folder, each backup weighted equally with or
        without a manifest: the middle size in bytes, or the
        mean of the two middle sizes for an even backup count
        (NIST/SEMATECH e-Handbook of Statistical Methods,
        1.3.5.1 Measures of Location). With no backup listed
        the median is undefined, never 0. No typical backup
        size is invented."""
        sizes = sorted(entry["size_bytes"] for entry in entries)
        if not sizes:
            return None
        middle = len(sizes) // 2
        if len(sizes) % 2:
            return Decimal(sizes[middle])
        return Decimal(sizes[middle - 1] + sizes[middle]) / 2

    @classmethod
    def _median_backup_size_text(cls, entries: list[BackupEntry]) -> str:
        median = cls._median_backup_size_bytes(entries)
        return "undefined" if median is None else f"{median:.2f} bytes"

    def backup_page(
        self,
        folder: str = "",
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        counts, _deliveries = self.store._backup_facts(self.store.db)
        count_text = ", ".join(f"{k} {v}" for k, v in counts.items())
        rows = ""
        entries: list[BackupEntry] = []
        if folder:
            entries = self.store.list_backups(folder)
            for entry in entries:
                manifest = entry["manifest"] or {}
                rows += (
                    f"<tr><td>{esc(entry['backup_path'])}</td>"
                    f"<td>{entry['size_bytes']}</td>"
                    f"<td>{esc(manifest.get('sha256') or 'no manifest')}</td></tr>"
                )
        body = f"""
        <p>Live database: <code>{esc(self.store.path)}</code> ·
        schema version {self.store.SCHEMA_VERSION} · {esc(count_text)}.
        A backup is a consistent SQLite copy plus a manifest with
        counts, delivery hashes, schema version, and file SHA-256.
        Image files and files already handed out are not included.</p>
        <p><a href="/backup/decisions/print">Printable backup
        decisions</a> register · <a href="/backup/decisions.csv">
        Download backup decisions as CSV</a>.</p>
        <h2>Create backup</h2>
        {
            self.form(
                "/backup",
                f'<label>Folder <input name="folder" '
                f'value="{esc(folder)}" required></label> '
                '<label>Created by <input name="created_by"></label>',
                "Create backup",
            )
        }
        <h2>Verify a backup (restore drill, changes nothing)</h2>
        {
            self.form(
                "/backup/verify",
                '<label>Backup file <input name="backup_path" required></label>',
                "Verify backup",
            )
        }
        <h2>Restore to a separate copy</h2>
        <p>Restore never overwrites the running database. It writes a
        separate copy you can point <code>LABELWARD_DB</code> at; the
        live database keeps running untouched, and pointing back
        undoes the switch. Restoring over an existing file first
        snapshots that file beside it, so the restore itself can be
        undone from its pre-restore snapshot.</p>
        {
            self.form(
                "/backup/restore",
                '<label>Backup file <input name="backup_path" required></label> '
                '<label>Restore to <input name="target_path"></label> '
                '<label>Restored by <input name="actor"></label> '
                '<label><input type="checkbox" name="confirm_overwrite" value="1"> '
                "Replace the target file if it exists (a pre-restore "
                "snapshot is kept)</label>",
                "Restore to separate copy",
            )
        }
        {
            f"<h2>Backups in {esc(folder)}</h2>"
            f'<p><a href="/backup/print?{urlencode({"folder": folder})}">'
            "Printable backups</a> sheet · "
            f'<a href="/backup.csv?{urlencode({"folder": folder})}">'
            "Download backups as CSV</a>. "
            f"Median backup size {self._median_backup_size_text(entries)}: "
            "the middle backup size in bytes over the backups "
            "listed in this folder (mean of the two middle sizes "
            "for an even count), each backup weighted equally "
            "with or without a manifest, after the "
            "NIST/SEMATECH e-Handbook of Statistical Methods, "
            "1.3.5.1 Measures of Location. With no backup listed "
            "it is undefined, never 0, and no typical backup "
            "size is set for you.</p>"
            "<table><tr><th>File</th><th>Bytes</th>"
            f"<th>SHA-256</th></tr>{rows}</table>"
            if folder
            else ""
        }
        """
        return self.page("Backup and restore", body, message, error)

    def _backup_entries(self, folder: str) -> list[BackupEntry]:
        if not (folder or "").strip():
            raise StoreError("enter the backup folder; no backup folder is assumed")
        return self.store.list_backups(folder)

    def backups_print_page(self, folder: str = "") -> bytes:
        """The backups in the entered folder as a clean printed
        sheet: the same list_backups rows as the Backup screen,
        no form; a backup without a readable manifest prints named
        as such, outside the with-manifest count."""
        entries = self._backup_entries(folder)
        with_manifest = sum(1 for e in entries if e["manifest"])
        total_bytes = sum(e["size_bytes"] for e in entries)
        rows = ""
        for entry in entries:
            manifest = entry["manifest"] or {}
            rows += (
                f"<tr><td>{esc(entry['backup_file'])}</td>"
                f"<td>{esc(entry['backup_path'])}</td>"
                f"<td>{entry['size_bytes']}</td>"
                f"<td>{esc(manifest.get('sha256') or 'no manifest')}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="4">No backups in this folder yet.</td></tr>'
        query = urlencode({"folder": folder})
        body = (
            print_head("Printable backups", "56rem")
            + f"""<p class="no-print"><a href="/backup?{query}">Back to Backup</a>
<a href="/backup.csv?{query}">Download backups as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable backups</h1>
<p>Folder {esc(folder)} · Backups {len(entries)} ·
With manifest {with_manifest} ·
Without manifest {len(entries) - with_manifest} ·
Total bytes {total_bytes} ·
Median backup size {self._median_backup_size_text(entries)}.
The median is the middle backup size in bytes over the backups
listed in this folder (mean of the two middle sizes for an even
count), each backup weighted equally with or without a manifest,
after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location; with no backup listed it is
undefined, never 0. The same rows as the Backup screen for
this folder; a backup without a readable manifest is named
"no manifest", never counted as verified.</p>
<table><tr><th>Backup file</th><th>Path</th><th>Bytes</th>
<th>SHA-256</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def backups_csv(self, folder: str = "") -> str:
        entries = self._backup_entries(folder)
        median = self._median_backup_size_bytes(entries)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "folder",
                "backup_file",
                "backup_path",
                "size_bytes",
                "sha256",
                "median_backup_size_bytes",
            ]
        )
        for entry in entries:
            manifest = entry["manifest"] or {}
            writer.writerow(
                [
                    _csv_cell(folder),
                    _csv_cell(entry["backup_file"]),
                    _csv_cell(entry["backup_path"]),
                    entry["size_bytes"],
                    _csv_cell(manifest.get("sha256") or "no manifest"),
                    "" if median is None else f"{median:.2f}",
                ]
            )
        return out.getvalue()

    @staticmethod
    def _typed_coordinate(value: str) -> float:
        digits = value.strip(" \t")
        body = digits[1:] if digits.startswith("-") else digits
        whole, dot, fraction = body.partition(".")
        plain = (whole.isdecimal() and (not dot or fraction.isdecimal())) or (
            not whole and dot and fraction.isdecimal()
        )
        if not plain:
            raise StoreError(
                f"box coordinate {value!r} is not a plain number; nothing was saved"
            )
        return float(digits)

    @staticmethod
    def parse_boxes(text: str | None) -> list[Annotation]:
        # Read coordinates as typed: raw float() would silently
        # accept spellings like "1_0" (ten) or "1e2" (a hundred),
        # and strip() would hide control characters around the
        # digits, landing a box the labeler did not write. A plain
        # number (Arabic-Indic digits included, one optional
        # decimal fraction, space/tab padding) parses as before.
        for char in text or "":
            if unicodedata.category(char) == "Cc" and char not in "\t\n\r":
                raise StoreError(
                    "box coordinates carry a control character "
                    f"U+{ord(char):04X}; nothing was saved"
                )
        annotations: list[Annotation] = []
        for line in (text or "").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 5:
                raise StoreError(f"box line {line!r} is not label,x,y,width,height")
            bbox = [BackupPagesMixin._typed_coordinate(v) for v in parts[1:]]
            annotations.append({"label": parts[0], "bbox": bbox, "coord": None})
        if not annotations:
            raise StoreError("enter at least one box")
        return annotations
