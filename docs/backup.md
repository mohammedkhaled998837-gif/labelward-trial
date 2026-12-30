## Backup and restore

This page explains backing up the database and restoring it without losing the current one.

The backups in the folder entered on the Backup screen also print as
a clean sheet (`/backup/print?folder=...`) and download as CSV
(`/backup.csv?folder=...`) with the same rows; no folder is assumed,
and a backup without a readable manifest is named as such.
Beside the backup count and total bytes the screen, sheet, and
every CSV row (`median_backup_size_bytes`) carry the median
backup size: the middle backup size in bytes over the backups
listed in the entered folder (mean of the two middle sizes for
an even count), each backup weighted equally with or without a
manifest, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. With no backup listed it
is undefined, never 0, and no typical backup size is set for you.
Every backup decision — created or restored, by whom, newest
first — prints as the Printable backup decisions register
(`/backup/decisions/print`, CSV at `/backup/decisions.csv`),
reading the same created/restored events as the Backup screen.
Beside the register counts, the printable register and every CSV
row (`median_backup_decisions_per_actor`) show the median backup
decisions per actor: the middle recorded backup created/restored
decision count per actor named in the register, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision
with no recorded actor stays outside the median, an actor with
no recorded decision is not invented as a zero, with no named
actor at all it is undefined, never 0, and no typical decision
count is imposed.

The Backup screen creates a consistent copy with SQLite's online
backup API (<https://www.sqlite.org/backup.html>, retrieved
2026-12-29) plus a manifest beside it: table counts, every delivery's
SHA-256, schema version, file size and SHA-256, who/when, and what is
not included (image files and files already handed out). Verify
re-reads the copy read-only and checks the manifest hash/size,
`PRAGMA integrity_check`
(<https://www.sqlite.org/pragma.html#pragma_integrity_check>) and
`PRAGMA foreign_key_check`
(<https://www.sqlite.org/pragma.html#pragma_foreign_key_check>),
counts, and delivery content hashes; a truncated file, a hash
mismatch, or a schema newer than this program is refused by name.
An empty, null, or non-object manifest is refused by name too —
it never skips the checks — as are non-whole counts, duplicate or
malformed delivery entries, and tables that are not part of a
Labelward backup. A backup filename containing `?` or `#` is read
as named; verify creates nothing beside it.
Backups started at the same moment each claim a distinct file
name, so every one is kept as its own verified backup/manifest
pair and none overwrites another; a backup that cannot finish is
refused by name, never a raw database or file error.
The backup folder and who creates the backup are read as typed: a
control character in either is refused by name and nothing is
written, never silently stripped into a different folder or name.
The backup, manifest, and restore target paths and who restores
are read as typed: a control character in any of them is refused
naming the field and its code, and nothing is verified, written,
or recorded.
Restore writes a **separate copy** and never overwrites the running
database: point `LABELWARD_DB` at the copy to use it, point back to
undo. Restoring over an existing file requires explicit confirmation
(a confirmation box typed as anything but ticked — ``0``, ``no`` —
is refused naming the field and the typed value on the delivery,
issue, training, and restore doors, and nothing is saved)
and first snapshots that file, so the restore itself can be undone
from its pre-restore snapshot. A stale `-wal`, `-shm`, or `-journal`
beside the file being replaced is moved aside under a
`.pre-restore-stale` name first, so it cannot replay over the
restored copy; a target still open in another program is refused
by name and left untouched. If the database file named at startup
is corrupt or is not a Labelward database, the program refuses by
name and exits without serving: set that file aside, restore a
backup copy, point `LABELWARD_DB` at the copy, and try again.
Related SQLite references:
`VACUUM INTO` (<https://www.sqlite.org/lang_vacuum.html>) and WAL
behaviour (<https://www.sqlite.org/wal.html>).

Sources: the verified references are collected in
[sources.md](sources.md).
