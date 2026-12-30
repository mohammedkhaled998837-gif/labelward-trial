# Import-bug fixtures

Files for the six import/form bugs that must not exist. Each file below is
a test input: the expected outcome is written next to it, and a test using
it must fail on a program that has the bug. Columns are the same as
`fixtures/clean/tasks.csv`:
`task_id,text,received_date,existing_label,labeler_id`. Label set:
`positive`, `negative`, `neutral`. Required cells: `task_id`, `text`,
`received_date`; `existing_label` and `labeler_id` are either both present
or both empty (an unlabeled task), never one without the other. Line
numbers count the header as line 1.

**Byte-exactness warning:** `tasks-windows1256.csv` and
`tasks-semicolon.csv` carry CRLF line endings and the first carries
Windows-1256 bytes. They must be committed and checked out byte-for-byte —
no line-ending conversion, no re-encoding — or the fixture stops testing
what it claims to test. SHA-256 of every file is listed below so any
conversion is visible.

## Bug 1 — Arabic CSV saved by Excel on Windows (Windows-1256)

### `tasks-windows1256.csv` (274 bytes, CRLF, no BOM)

Bytes are Windows-1256, exactly as Excel on Windows saves "CSV" — Arabic
text, no BOM, CRLF. SHA-256
`ec1270d47b72f8b51e286a057ad767733f2f4f94b66b40fac4c9973a9d2c92b0`.
4 data rows (`W-01`–`W-04`), Arabic support messages with diacritics
(شكرًا، عليّا، أغيّر) and Arabic punctuation (، ؟).

### `tasks-windows1256.expected-utf8.csv` (377 bytes, CRLF, no BOM)

The same content in UTF-8: decoding the Windows-1256 file as Windows-1256
gives exactly the text of this file decoded as UTF-8, character for
character. SHA-256
`2c52a92106df4c1380f1ba7dd8a504543607bd7c7051708874a7253f019f9b7b`.

Expected outcome:

- User chooses **Windows-1256**: 4 tasks imported, Arabic text preserved
  exactly as in the expected file. No character lost, none replaced.
- User chooses **UTF-8** for this file: strict decoding fails (first bad
  byte at position 59), the whole file is rejected with a message naming
  the encoding problem, **0 imported**. Never a partial import with the
  Arabic silently deleted, and never "success".
- Reading with `errors='ignore'` or `errors='replace'` fails this test by
  construction: the imported text would differ from the expected file.

## Bug 6 — Semicolon-delimited file

### `tasks-semicolon.csv` (380 bytes, UTF-8, CRLF, no BOM)

The same 4 tasks (`W-01`–`W-04`), fields separated by `;`. One text
contains a comma (`لسه المشكلة موجودة, ومحدش رد عليّا`), one contains a
quoted semicolon (`"تم الخصم مرتين; أرجو المراجعة"`). SHA-256
`1ea42179dce1955a76f4f988e36b1aa7a0d645c80af0b73101e1a3ef00f018da`.
Parsed with `;` every row has 5 fields; parsed with `,` the header is a
single field — that mismatch is the tell.

Expected outcome: either the file is read correctly (delimiter detected
or chosen and shown to the user) and 4 tasks are imported with the comma
and semicolon inside the texts intact, **or** it is rejected with a
message that names the delimiter as wrong (semicolon found, comma
expected). Never an incomprehensible error, and never a "successful"
import of one-column garbage rows.

## Bug 5 — All-wrong file reported as applied

### `tasks-all-invalid.csv` (239 bytes, UTF-8, LF, no BOM)

Header plus 5 data rows, **every row wrong**. SHA-256
`f6c9387472f913b2ac6d96b625337363a68a7ab484ba70377567f0d27a4752fa`.

| Line | Error |
|---|---|
| 2 | missing `task_id` |
| 3 | missing `text` (`X-03`) |
| 4 | unreadable date `2026-13-40` (`X-04`) |
| 5 | unknown label `angry` (`X-05`) |
| 6 | `existing_label` present, `labeler_id` empty (`X-06`) |

Expected outcome: 5 rows read, **0 imported**, 5 rejected, all 5 errors
listed with line numbers in one report, and the result says plainly that
nothing was imported. The words "success" / "applied" must not appear as
the outcome of this import.

## Bug 3 — Empty cell filled by a program value

### `tasks-empty-cells.csv` (417 bytes, UTF-8, LF, no BOM)

Header plus 8 data rows: 2 valid, 6 with an empty required cell.
SHA-256
`18fc3c1af6c7d4b215130b95b9ab2a49699708b861391eaeb1c3bd6d8e3b7bc5`.

| Line | Outcome |
|---|---|
| 2 | — valid (`E-01`, unlabeled: both optional cells empty) |
| 3 | error: missing `task_id` |
| 4 | error: missing `text` (`E-04`) |
| 5 | error: missing `received_date` (`E-05`) |
| 6 | error: `existing_label` present, `labeler_id` empty (`E-06`) |
| 7 | error: `labeler_id` present, `existing_label` empty (`E-07`) |
| 8 | — valid (`E-08`, `negative` by 12) |
| 9 | error: `text` is whitespace only (`E-09`) — empty, not content |

Expected outcome: 8 rows read, 2 imported, 6 rejected, all 6 errors
listed with line numbers in one report. No empty cell is filled with a
program value: no invented task id, text, date, label, or labeler. The
valid unlabeled row (line 2) proves both-empty optional cells stay legal.

## Bug 2 — Same file applied twice

### `tasks-duplicate-first.csv` and `tasks-duplicate-second.csv`

Identical bytes, 231 bytes each, UTF-8, LF, no BOM. SHA-256 (both)
`57b7aca23b1f202a9c9e03fd2136cd49cad85c62b10220520d95ffd82e9586b3`.
3 valid tasks (`D-01`–`D-03`). The second file is the same batch arriving
again under a different name — identity is the content (hash and/or batch
number), not the file name.

Expected outcome: first import applies 3 tasks. Second import is
**rejected as a repeat** of an already-applied file/batch, 0 new tasks,
and every count (tasks, labels, per-labeler totals) is unchanged — the
numbers do not double.

## Bug 4 — Foreign POST to the local screen

No fixture file: this is a form test, not an import file. Expected
outcome: a POST with a foreign `Origin` or `Host`
header is rejected, a POST without the form's CSRF token is rejected, and
a same-origin POST carrying the token succeeds.
