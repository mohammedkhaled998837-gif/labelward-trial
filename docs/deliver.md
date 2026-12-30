### 7. Deliver the final batch with a quality report

This page explains how the final batch is delivered with its quality
report, and how the counts reconcile.

On the **Deliver** page, create each delivery file. Counts always
reconcile: imported = delivered + excluded, with blocked tasks listed
by id and reason. A task with no final label or open rework blocks
delivery unless you tick **explicitly exclude** — excluded tasks are
then listed, with reasons, in the quality report. A task can also be
excluded by decision on its task page (and un-excluded, until the
batch is delivered). An exclusion reason or excluder typed with a
control character is refused by name, with its U+XXXX code, and
nothing is excluded — it is never silently dropped or stored
invisibly. Deliveries
are recorded on the Deliver page with their file name, counts, date,
delivery version, and SHA-256; downloading is from that list. The
delivery note is capped at 50,000 characters, like the adjudication
reason; a longer note is refused by name with its length and nothing
is recorded, even when the same delivery already exists. A delivery
note or deliverer name typed with a control character is likewise
refused by name, naming the field and the character code, and nothing
is recorded (tab stays allowed, and line breaks stay allowed in the
note). Each
delivery version is a **frozen snapshot**: its files are never
rewritten. A changed final state starts the next version beside the
old files — the earlier version stays downloadable, marked
superseded, and a delivery is marked **stale** if the batch changed
after it was made without a new version. Once a batch has been
delivered, its finals cannot change quietly through labeler actions:
resubmitting, withdrawing, sending back, reassigning, assigning new
work, excluding a delivered task, and renaming a label are all
refused by name, pointing at **Correct delivered final** (section
10) — the only path, with a new fact and a written reason. Undoing
an exclusion recorded in the delivery is likewise refused by name:
it would leave the task neither delivered nor excluded, outside the
frozen counts (imported = delivered + excluded), with no way back
from the screen. The label
set, quality bar, and batch name are likewise frozen once delivered,
and labelers who worked a delivered batch cannot be renamed, swapped,
or merged quietly, so live provenance keeps matching the frozen
report. Files already handed out
cannot be recalled; the new version supersedes them. Exporting
the same batch state twice gives identical batch files; the quality
report differs at most in its generation date.

The batch's **Printable delivery plan** sheet prints the Deliver
screen's plan before a delivery is created — imported =
deliverable + blocked + excluded, final counts, open rework, and
one row per task with its state and reason — read from the same
plan as the screen, with signature lines; the same plan downloads
as CSV, one row per task, with formula cells escaped. Beside the
counts, the Deliver screen, the sheet, and every plan CSV
row (`deliverable_percent`) show the deliverable share:
deliverable tasks over imported tasks, two decimals half-up.
With nothing
imported the share is undefined, never 0, and no
deliverable-share target is set for you. Beside it, the same
screen, sheet, and every plan CSV row (`blocked_percent`) show
the blocked share: blocked tasks over imported tasks, two
decimals half-up, with excluded tasks outside the numerator
because they were set aside explicitly. With nothing imported
the blocked share is undefined, never 0, and no blocked-share
target is set for you. Beside it, the screen,
the sheet, and every plan CSV
row (`median_blocked_per_reason`) show the median blocked
tasks per recorded reason: the middle blocked count per
reason, or
the mean of the two middle counts for an even reason count,
each recorded reason weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1). Deliverable and excluded tasks stay
outside, a reason with no blocked task is not invented as a
zero, no blocked task at all is undefined, never 0, and no
typical blocked count is set. Printing it creates no delivery.

The batch's **Delivery note (print)** page prints one delivery
note per delivery version for handing to the client: batch, version,
status (current, superseded, or withdrawn), who delivered and when,
the recorded note, and every frozen file with its format, filename,
delivered/excluded counts, and full SHA-256, with blank delivered-by
and received-by signature lines. It is read from the frozen delivery
record exactly as delivered and changes nothing; counts belong to
each file and are never added across formats, because the same tasks
repeat in every format. Beside the version and file counts on
screen and on the printed note, and as the last column of every
delivery-note CSV row (`median_delivered_tasks_per_file`), stands
the median delivered tasks per delivered file: the middle recorded
delivered count among the note's files, or the mean of the two
middle counts for an even file count, each file weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); with no delivered
file it is undefined, never 0, and no typical file size is
set. The same note downloads as CSV, one row per file, with
formula cells escaped.

The batch's **Printable delivery history** sheet prints the whole
frozen register from the Deliver screen — every delivery version
with its kind, status, reason, who and when, and every delivered
file with its counts and full SHA-256 — read from the same rows as
the screen, with signature lines; the same register downloads as
CSV, one row per file with its version's status, with formula
cells escaped. Beside the versions, the Deliver screen, the
sheet, and every delivery-history CSV
row (`median_files_per_version`) show the **median files per
delivery version**: the middle per-version file count, or the
mean of the
two middle counts for an even number of versions (median
definition: [docs/sources.md](sources.md)); every recorded
version counts once, files with no version number stay out, with
no delivery version it is undefined, never 0, and no typical
files per version is set. Printing it creates no delivery. The
**Printable
deliveries across batches** register (`/all-deliveries/print`, CSV
at `/all-deliveries.csv`) lists every frozen delivery version and
file handed out across batches as recorded, newest first, so who
delivered each version and why keeps its paper trace. Beside the
register counts, the printable register and every CSV
row (`median_delivery_versions_per_batch`) show the median
delivery versions per batch: the middle frozen
delivery-version count per batch named in the register, or the
mean of the two middle counts for an even batch count, each
such batch weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a batch never delivered is not invented as a zero,
with no delivery version at all it is undefined, never zero,
and no typical version count is imposed. Beside it, the
printable register and every CSV
row (`median_all_delivery_versions_per_creator`) show the
median delivery versions per creator across batches: the
middle frozen
delivery-version count per named creator, or the mean of the two
middle counts for an even creator count, each such creator
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a version
with no recorded creator stays outside the median with no
creator invented, a creator with no version in the register is
not invented as a zero, with no named creator at all it is
undefined, never zero, and no typical version count is imposed.

File names are the batch name (slugified) plus a suffix:

| Delivery | File name | Contents |
|---|---|---|
| Label Studio JSON | `<batch>-label-studio.json` | Every delivered task with its final label as an annotation |
| CSV | `<batch>-final.csv` | One row per task: id, text, image, final label, provenance, adjudication reason, final by, original metadata. A cell starting with `=`, `+`, `-`, `@`, tab, or carriage return is prefixed with `'` so a spreadsheet shows the text instead of running it as a formula |
| COCO JSON | `<batch>-coco.json` | Image work only: images, annotations with `bbox` `[x, y, width, height]` in pixels, categories. A classification batch produces no COCO file and says why |
| Quality report | `<batch>-quality-report.md` (and `.json`) | Counts, overlap, original and current agreement with sources, disagreements and adjudication reasons, per-labeler profiles, work sent back and its outcome, exclusions |

In Label Studio and COCO files, only a canonical ASCII decimal
task id (no leading zeros, at most 18 digits) becomes the
numeric `id` itself. Any other id — non-ASCII digits, leading
zeros, very long digit strings,
or text — is carried verbatim as `external_id` and the numeric id is a
sequential number that cannot collide with a converted one, so no task
identity is rewritten or lost in delivery.

Sources: the verified format and measure references are collected in
[sources.md](sources.md).
