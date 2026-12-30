### 1. Import a batch

This page explains how a batch of tasks enters Labelward from a file
you choose, and what you must declare yourself at import.

Open **Import a batch** and choose the file. You decide, by name, what
the program must not invent:

- **Batch name** — its own name; a name already used is refused.
  A batch name typed with a control character is refused by name,
  with its U+XXXX code, on import and on renaming, and nothing is
  saved — it is never silently dropped or stored invisibly.
- **Recorded dates** — batch, delivery, joining/leaving, instruction
  activation, training, and correction forms each take a lead-entered
  date (YYYY-MM-DD; blank = today in your own timezone, the entry date, said beside the
  field). Month reports count a batch in its recorded date's month,
  so work recorded late still lands in its own month. A written date
  that is not a real YYYY-MM-DD date refuses the whole action with
  nothing changed; other ISO forms such as `20440719` or `2044-W29-4`
  are refused by name, not silently normalized. The month report's
  own period start and end dates are read the same strict way, so a
  period written in another ISO form is refused by name instead of
  silently reporting an empty month. Owner: the QA lead;
  no external source sets these
  dates. Reassigned work cites the instruction version in force at
  reassignment, and batch reports name every cited version.
- **Label set** — one label per line. A label outside the set is an
  import error, never a silent new label. The batch screen's Label
  set section links a printable label set register and CSV: the
  current labels in set order and every recorded add, rename, and
  removal newest first with who did it, on one clean page with no
  controls, ready to print or save as PDF and sign by hand. Beside
  its counts, the printable register and every CSV row
  (`median_label_set_changes_per_actor`) show the median label set
  changes per actor in this batch: the middle recorded label set
  change count per actor named in the register, each such actor
  weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a change
  with no recorded actor stays outside the median, an actor with
  no recorded change is not invented as a zero, with no named
  actor at all it is undefined, never 0, and no typical change
  count is imposed. The
  **Printable label-change decisions across batches** register
  (`/label-change-decisions/print`, CSV at
  `/label-change-decisions.csv`) lists every recorded label add,
  rename, and removal across batches as recorded, newest first,
  so who changed each label set keeps its paper trace. Beside
  the register counts, the printable register and every CSV row
  (`median_label_change_decisions_per_batch`) show the median
  label-change decisions per batch: the middle recorded label
  add/rename/remove decision count per batch named in the
  register, each such batch weighted equally (NIST/SEMATECH
  e-Handbook 1.3.5.1); a batch with no recorded decision is not
  invented as a zero, with no decision at all it is undefined,
  never 0, and no typical decision count is imposed. Beside it,
  on the printable register and every register CSV row
  (`median_all_label_change_decisions_per_actor`), stands the
  median label-change decisions per actor across batches: the
  middle recorded label add/rename/remove decision count per
  named actor across batches, each such actor weighted equally
  (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded
  actor stays outside, an actor with no recorded decision is not
  invented as a zero, and with no named actor at all the median
  is undefined, never 0. For
  COCO, leave it empty to
  use the categories in the file. Label identity ignores letter case,
  Unicode format characters, and whitespace spelling (and reads NFD
  as NFC): `Yes`, `YES`, and `Yes` with a format character inside
  are one label — listing
  two of them is refused naming the existing spelling, an answer
  spelled as a look-alike is stored under the set's spelling, and a
  label over 300 characters is refused naming its length and the
  limit. A label typed with a control character is refused by name,
  with its U+XXXX code, on adding it to the set and on renaming a
  label, and nothing is saved — it is never silently dropped or
  stored invisibly. A COCO category name is read as written the
  same way: a control character in it, or a name blank once read,
  rejects that category by its record number (naming the U+XXXX
  code), and boxes on it are rejected as matching no category,
  while clean, tabbed, and Arabic category names import as before. A COCO category's `supercategory` is read as written too: a present value that is not text, or carries a control character except tab, rejects that category naming its record number and the typed value or U+XXXX code, and a clean non-blank supercategory is named in one summary warning as set aside — the label set stores category names only, so a COCO delivery writes an empty supercategory — while blank, absent, and null import as before with no warning. A COCO image file name is read as written the same way: a control character in it, or a name blank once read, rejects that image record by its record number (naming the U+XXXX code) instead of being stored invisibly as the task's image, while clean, Arabic, and space/tab-padded names import stored exactly as written. A COCO annotation's `iscrowd` and `area` are read as written too: a present `iscrowd` that is not the whole number 0 or 1, or a present `area` that is not a number that is not negative, rejects that annotation naming the field and the typed value instead of being stored unchecked (a string `"0"` never draws a crowd warning), while clean and absent values import as before. A COCO annotation's `keypoints` and `num_keypoints` are read as written too: present keypoints that are not [x, y, v] triples with finite x/y and whole v in 0/1/2, or a present num_keypoints that is not a whole number matching the labeled (v > 0) count, rejects that annotation naming the field and the typed value, while clean non-empty keypoints import the box as before and are named in one summary warning as set aside — the batch stores boxes only, so a COCO delivery writes no keypoints — and absent, null, and empty import as before with no warning. Extra fields on a COCO annotation beyond the ones the batch stores are read as written too: a control character (except tab or a line break) in an extra field name or string value, nested included, rejects that annotation naming the field path and the U+XXXX code, while clean extra fields import the box as before and are named in one summary warning as set aside — the batch stores boxes only, so a COCO delivery writes none of them. A COCO image's `width` and `height` are read as written too: a present dimension that is not a finite number above 0, or a dimension present without its companion, rejects that image record naming the field and the typed value (and its annotations as matching no imported image) instead of importing with both dimensions silently dropped, while a clean pair and both-absent import as before. A COCO image's `license` and `date_captured` are read as written too: a present license that is not a whole number, or a present date_captured that is not text or is blank once read, rejects that image record naming the field and the typed value instead of being stored unchecked or silently skipped, while clean and absent values import exactly as before. The rest of a COCO image record is metadata read as written too: a control character (except tab or a line break) in a metadata field name or string value, nested in a list or object or in an unchosen `coco_url`/`flickr_url` included, rejects that image record naming the field path and the U+XXXX code instead of being stored invisibly in metadata that travels into deliveries, while clean, Arabic, padded, blank, and multi-line values import exactly as written. A COCO file's top-level `info` and `licenses` sections are read as written too: a present `info` that is not an object, a present `licenses` that is not a list of objects, or a control character (except tab or a line break) in either refuses the whole file naming the section and the typed value or U+XXXX code, with nothing imported, while a clean non-empty section imports as before and is named in one warning as set aside, because the batch stores images, annotations, and categories only and a COCO delivery writes its own info and empty licenses; absent, null, and empty sections import with no warning. Who adds, removes, or renames a label, and who
  withdraws a label, reassigns work, edits a rework note, or
  un-excludes a task, is read as typed the same way: a control
  character in that name is refused by name and nothing changes,
  even on a door that was already done. Task ids in one file have the same identity: `T1`, `t1`,
  and `T1` with a format character inside are one task, and the
  look-alikes are rejected by line/record as duplicates. An id
  written in a JSON file (a Label Studio task id; a COCO image,
  category, or annotation id) is read as written: a control
  character in it (except tab) rejects that record, category, or
  annotation naming its record number and the `U+XXXX` code,
  instead of vanishing around the clean id or being stored
  invisibly in it; clean, Arabic, numeric, and space/tab-padded
  ids import as before.
- **File encoding** — UTF-8 or Windows-1256. Excel on Windows saves
  Arabic CSV as Windows-1256. Decoding is strict: a file that is not
  valid in the chosen encoding is rejected whole, with a message naming
  the problem; no character is ever dropped or replaced.
- **Labeler names for IDs already in the file** — Label Studio's
  `completed_by` is a user ID number, not a name, so name each ID as
  `11=Name`, one per line. An unnamed ID is an import error; the program
  never invents a name.
- **Which field holds what** — for Label Studio, the text/image fields
  in `data`, the `from_name` that holds the label, and a date field to
  check. For CSV, the column names (id, text, image, existing label,
  labeler, date) and the delimiter (detect-and-show, comma, semicolon,
  or tab). Column meanings are confirmed by you, not guessed.

The import choices themselves (file format, task type, encoding,
delimiter, date order, box coordinates) are read as typed: a
control character in one, or a value the form never offered, is
refused naming the field and the typed value, with 0 imported —
never silently trimmed, defaulted, or stored as typed. The typed
field and column names (text/image field, `from_name`, date field,
existing-labeler name, CSV column names) are read as typed the same
way: a control character (except tab) in one refuses the import
naming the field and its `U+XXXX` code, with 0 imported, instead of
trimming to the clean name or reading as blank so a default or "no
check" silently replaces it; space/tab padding reads as the clean
name. The batch name, project answer, new-project name, recorded
date, and project actor typed in the same form are read as typed
the same way: a control character (except tab) in one refuses the
import naming the field and its `U+XXXX` code, with 0 imported,
instead of trimming to the clean value or reading as blank so
today or no actor silently replaces it; space/tab padding reads
as the clean value. The recorded date is read as typed wherever it
is entered, not only at import: a control character in it, or a
control-only value, is refused naming the field and its `U+XXXX`
code instead of reading as blank so the entry date silently
replaces it.

The import report lists **every** error at once with its line number
(CSV) or record number (JSON), and counts records read, imported, and
rejected, plus annotations read, imported, rejected, and cancelled —
annotations read always equals imported + rejected + cancelled, so no
annotation is read and then left unaccounted for. It
shows the encoding and delimiter the file was read with, and it can be
re-opened any time from the home page. The **Printable batches
sheet** and **Batches CSV** carry every batch on the home page as
recorded, with archived batches named by who archived them and why,
outside the active count. Beside the batch list the home screen,
the printed sheet, and every Batches CSV row (`median_tasks`) show
the **median standing batch tasks**: the middle task count of the
standing batches, or the mean of the two middle counts for an even
number of standing batches (median definition:
[docs/sources.md](sources.md)); archived batches stay out,
with no standing batch it is undefined, never 0, and no typical
batch size is set. Beside it the same screen, printed sheet, and
every Batches CSV row (`median_labels`) show the **median labels
per standing batch**: the middle label count of the standing
batches, or the mean of the two middle counts for an even number
of standing batches (median definition:
[docs/sources.md](sources.md)); archived batches stay out,
with no standing batch it is undefined, never 0, and no typical
label-set size is set. Beside them the same screen, printed sheet,
and every Batches CSV row (`median_overlap_per_standing_batch`)
show the **median entered overlap per standing batch**: the middle
double-labeled task count the lead entered for a standing batch,
or the mean of the two middle counts for an even number of such
batches (median definition: [docs/sources.md](sources.md)).
A standing batch with no overlap recorded yet stays out and
invents no zero, an entered 0 counts as recorded, archived
batches stay out, with no standing batch carrying a recorded
overlap it is undefined, never 0, and no typical overlap count
is set. The same report prints as a
clean sheet (Printable import report, beside a CSV download of the
same counts, errors and warnings) for the file. Beside the records
read/imported/rejected counts, the report screen, the printable
sheet and every import CSV row (`imported_share_percent`) carry
the imported share: imported records as a percent of records
read, two decimals half-up. No records read is undefined, never
0, zero imported from records read is a true 0.00%, and no
target share is set. The **Printable
import reports sheet** and **Import reports CSV** carry every import
report, not only the latest the home page shows, with a reversed
import named outside the standing sums and an import that brought
in nothing named as such. Beside the standing sums, the sheet and
every CSV row (`median_imported_per_standing_report`) carry the
median imported records per standing report: each standing report
weighted equally, a reversed report outside, a standing report
that imported nothing counting its recorded zero, undefined never
0 with no standing report, and no typical import size set (median
definition: NIST/SEMATECH e-Handbook 1.3.5.1, in
[docs/sources.md](sources.md)). The **Printable import guide** and
**Import guide CSV**, linked from the Import screen, carry the
choices that screen offers — the projects it offers (withdrawn or
merged named, not offered), formats, task types, encodings, CSV
columns and delimiters — on one clean sheet to hand to whoever
prepares the file, with nothing preselected. An import that brought in
nothing says **"0 imported — nothing was imported"**; it never says
success. A file whose shape would silently drop part of itself is
refused by name with 0 imported: a CSV header that repeats a column
name (`id,id` — the second column would replace the first), a CSV
header column with a blank name or a control character in its name
(named by column position, with its U+XXXX code), and a
CSV label cell carrying a control character is refused naming its
line, the label column, and its U+XXXX code instead of being
stripped to the clean label or read as empty, and a
JSON object that repeats a key. A CSV task-id or labeler cell
carrying a control character (except tab) rejects that record
naming its line, the column, and its U+XXXX code, instead of
trimming to a clean id or crediting the label to someone else;
space/tab padding reads as the clean value. A CSV image cell
carrying a control character (except tab) likewise rejects that
record naming its line, the image column, and its U+XXXX code,
instead of trimming to a clean image name or reading as no image;
space/tab padding reads as the clean name and a blank cell stays
absent. A CSV column you did
not map is kept as item metadata exactly as written, so a control
character (except tab or a line break) in such a cell rejects that
record naming its line, the column, and its U+XXXX code instead of
being stored invisibly and travelling into deliveries. A CSV text
cell carrying a control character (except tab or a line break)
likewise rejects that record naming its line, the text column, and
its U+XXXX code instead of being stored invisibly in task text that
travels into deliveries; a NUL character keeps its warning and is
stored exactly, and clean, Arabic, tabbed, and multi-line text
imports exactly. A CSV row with fewer fields than the header (a
truncated export line) likewise rejects that record naming its
line and both field counts, instead of its missing trailing
columns reading as absent and the task importing in silence; a
full row with written-empty trailing cells imports as before.
Label Studio
`was_cancelled` must be
the JSON boolean `true`/`false`; the string `"false"` is refused
naming the field instead of counting as cancelled and losing the
label. JSON types are read as written, never coerced: a task,
image, or category id is a string or a whole number (539 and
`"539"` are one task), so `true`, `539.0`, or `[539]` as an id is
refused by record naming the value instead of being stored as
`True`, splitting from `539`, or stored as `[539]`; text, image,
file name, category name, label choices, and `completed_by_name`
must be text, and a COCO annotation's `image_id`/`category_id`
must be an id as written, so `true` never lands a box on image 1.
An annotator name in the file (`completed_by_name`, or the name you
give a `completed_by` id) is read as written: a control character
(except tab) or a blank name rejects that annotation naming its
record and the `U+XXXX` code, instead of creating a second,
invisible labeler beside the clean name and splitting agreement;
space/tab padding around a name reads as the clean name. A label entry in the file (`choices`, `rectanglelabels`, `labels`) is read as written the same way: a control character (except tab) or a blank label rejects that annotation naming its record, the field, and the `U+XXXX` code, instead of importing as the clean label or being stored as an empty label; clean, look-alike, and space/tab-padded labels import under the set's spelling as before. A span's offsets in the file (`labels` start/end) are read as written the same way: a present offset that is not a whole JSON number, a negative offset, or an end before its start rejects that record naming the annotation, the field, and the value, instead of being stored as a span nobody wrote; absent offsets stay absent and clean offsets import as before. A span's text in the file (`labels` value.text) is read as written the same way: a present span text that is not text, or that carries a control character other than tab/CR/LF, rejects that record naming the annotation and the value or `U+XXXX` code, instead of being stored and delivered as a span nobody wrote; absent text stays absent and clean text imports exactly as written. A result's source in the file is read as written the same way: a present source that is not text, is blank, or carries a control character other than tab rejects that record naming the annotation and the value or `U+XXXX` code, instead of being stored and delivered as an origin nobody wrote; absent source stays absent and clean source imports exactly as written. An annotation's `lead_time` in the file (the seconds the labeler spent) is read as written the same way: a present value that is not a finite JSON number of seconds not below 0 rejects that record naming the annotation and the value, instead of the timing being dropped in silence or read as seconds nobody wrote; absent and null stay absent and a clean lead_time is carried exactly. An annotation's `created_at`/`updated_at` in the file are read as written the same way: a present value that is blank, carries a control character (except tab), or is not text rejects that record naming the annotation, the field, and the value or `U+XXXX` code, instead of the annotation's times being dropped in silence clean or poisoned alike; absent and null stay absent and clean times are carried exactly, cancelled annotations included. A result's `from_name`/`to_name` in the file are read as written the same way: a present name that is not text, is blank, or carries a control character other than tab rejects that record naming the annotation, the field, and the value or `U+XXXX` code, instead of never matching the chosen name and being set aside with an invisible character in the warning; absent names stay absent and clean names behave as before. A rectangle result's image dimensions and rotation in the file (`original_width`/`original_height`, `rotation`) are read as written the same way: present dimensions must come as a pair of finite JSON numbers above 0, and a present dimension that is not one, a one-sided dimension, or a present rotation that is not a finite JSON number rejects that record naming the field and the value (the missing field for a one-sided dimension), instead of becoming an image size or a rotation nobody wrote; absent values stay absent and clean values import as before. The same rotation reading applies to a `choices` or `labels` result, whose rotation is carried the same way: a present rotation that is not a finite JSON number rejects that record naming the annotation and the value, instead of being stored as degrees nobody wrote. A source annotation or result id in the file is read as written the same way: a present id that is blank, carries a control character (except tab), or is not text or a whole JSON number rejects that record naming the annotation, the field, and the value or `U+XXXX` code, instead of being stored as an identity nobody wrote; absent ids stay absent and clean ids import exact. A task's `created_at` in the file is read as written the same way: a present value that is blank, carries a control character (except tab), or is not text rejects that record naming the record and the value or `U+XXXX` code, instead of being stored in the task metadata as a time nobody wrote or silently dropped; absent stays absent and clean text imports exactly. A task's `updated_at` is read the same way and carried into the same metadata, instead of being dropped in silence clean or poisoned alike. A task's `project` in the file is read as written the same way: a present value that is blank, carries a control character (except tab), or is not text or a whole JSON number rejects that record naming the record and the value or `U+XXXX` code, instead of which project the task came from being dropped in silence; absent and null stay absent and a clean project is carried exactly into the same metadata. The other task `data` fields carried into metadata are read as written the same way: a control character other than tab/CR/LF in a metadata field name or string value, nested values included, rejects that record naming the field and the `U+XXXX` code, instead of being stored and delivered invisibly; clean metadata imports exactly as written. A task text field over 16,777,216 characters is rejectednaming the field, its length, and the limit (the same deliberate
limit in CSV and Label Studio files), and a NUL character in the
text is warned about by line/record, stored exactly as written.
Importing the **exact same file again is refused** — the
file's SHA-256, shown on the report, is its identity, so a repeat
cannot double the batch. To reverse an import, delete the batch from
its page (it asks you to type the batch name); the same file can then
be imported again. Every reversed import is recorded and prints as
the deleted batches register (`/batches/deleted/print`, CSV at
`/batches/deleted.csv`), newest first. Beside the register total, the home screen, the printable register and every CSV row (`median_deleted_batches_per_recorded_detail`) show the median deleted batches per recorded detail: the middle deletion count per distinct recorded detail in the register, each such detail weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A standing batch stays outside the register and is not invented as a zero, a deletion with no recorded detail is excluded, with no recorded detail at all it is undefined, never 0, and no typical deletion count is imposed. A batch that has been delivered cannot be deleted
this way — the refusal names the delivery, and the frozen files and
their history stay. The typed batch-name confirmation, and the fiscal
year and its typed confirmation when deleting live year data, are read
as typed: a control character (except tab) is refused naming the field
and its U+XXXX code, and nothing is deleted — it is never silently
stripped so the clean spelling deletes.

Dates are kept as written and also normalized. ISO `YYYY-MM-DD` always
reads year-month-day; a slash date reads day-first or month-first only
when one side is above 12, or when you chose the order at import. A
date that cannot be read, or whose order would have to be guessed, is
an error with its line/record number. A date value is read as written:
a control character (except tab) in it refuses the record naming its
U+XXXX code, never stripped to the clean date; space/tab padding and
Arabic-Indic digits still read. The task page shows the original
date, the normalized date, and how it was read.

**Worked example** — `fixtures/clean/label-studio-export.json`:
batch name `support-messages-december`, format Label Studio JSON, task
type Classification, label set `positive` / `negative` / `neutral`
(one per line), encoding UTF-8, text field `text`, image field
`image`, `from_name` `sentiment`, date field `received_date`, labeler
names `11=Sara` and `12=Omar`. Expected report: 12
records read, 12 imported, 0 rejected; 23 annotations (22 labels, 1
cancelled). The typed label set and labeler names are read as
written: a control character in either refuses the import naming
the field and its U+XXXX code, a labeler-names line that is not
`id=name` or repeats an id refuses naming the line or id, and 0 is
imported — none of them is silently stripped, ignored, or
replaced; space/tab padding imports as before.

Sources: the verified format references are collected in
[sources.md](sources.md).
