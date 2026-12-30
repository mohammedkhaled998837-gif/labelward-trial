### 6. Send weak work back

This page explains how weak work is sent back for rework and how it
returns to the labeler's queue.

On a task page, send a submitted answer back with a note saying what
to fix and who sends it. It returns to that labeler's queue with the
note attached; the original answer, the final label, and the
adjudication reason all stay on record. Or set a **quality bar** on
the batch page (percent match with the final label, set by name) and
use "Send back wrong work of labelers below the bar". No bar set, no
automatic send-back — sending back by your own judgment always works. The bar reads with two decimal places everywhere (75.00%), like the money lines.
The **Printable quality bar** sheet and its CSV carry the current bar and every set/cleared change with who and when, reading the same batch row and events as the batch screen. Beside its counts, the printable register and every CSV row (`median_quality_bar_decisions_per_actor`) show the median recorded quality-bar decision count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. The **Printable quality-bar decisions across batches** register (`/quality-bar-decisions/print`, CSV at `/quality-bar-decisions.csv`) lists every recorded quality-bar set and clear across batches as recorded, newest first, so who set or cleared each batch's bar keeps its paper trace. Beside the register counts, the printable register and every CSV row (`median_quality_bar_decisions_per_batch`) show the median quality-bar decisions per batch: the middle recorded quality-bar set/cleared decision count per batch named in the register, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded decision is not invented as a zero, with no decision at all it is undefined, never 0, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_quality_bar_decisions_per_actor`) show the median recorded quality-bar decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed.
The bar percent is read as typed: plain digits with an optional
decimal fraction (Arabic-Indic digits included); a spelling like
`8_0` or `8e1`, or a control character around the digits, is
refused naming the typed value and no bar is set or changed.
The send-back note is required and capped at 50,000 characters, like
the adjudication reason; a longer note is refused by name with its
length and nothing is sent back. A send-back note or name typed with
a control character is refused by name, naming the field and the
character code, and nothing is sent back; tab stays allowed, and
line breaks stay allowed in the note. The same refusal covers who
sets or clears the quality bar, who renames the batch, who undoes
an adjudication, and who recalls a send-back: a control character
in that name is refused by name and nothing changes. Batch identity ignores letter case,
Unicode format characters, and whitespace spelling on import and
rename, and batch names over 300 characters are refused with their length named, so look-alike
spellings cannot split one batch into two. The batch page's
Correct this batch section links a printable batch name history
(`/batch/<id>/name-history/print`, CSV at
`/batch/<id>/name-history.csv`): the current name and every
recorded rename newest first with who renamed it and when, from
the same event log the batch screen shows; printing it renames
nothing. Beside its counts, the printable register and every CSV
row (`median_renames_per_renamer`) show the median recorded
rename count per renamer named in the register — the middle
count, or the mean of the two middle counts for an even renamer
count, each such renamer weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a rename with no recorded renamer stays
outside, a renamer with no recorded rename is not invented as a
zero, no named renamer at all is undefined, never zero, and no
typical rename count is imposed. The **printable batch-identity decisions across batches**
register (`/batch-identity-decisions/print`, CSV at
`/batch-identity-decisions.csv`) lists every recorded batch rename
and deletion (reversed import) newest first with the batch as
recorded now, the recorded detail, and who decided, from the same
events; printing it renames and deletes nothing. Beside its
counts it shows the median batch-identity decisions per
batch: the middle recorded rename/deletion decision count
per batch named in the register, each such batch weighted
equally (the mean of the two middle counts for an even
count; NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location), on every CSV row as
`median_batch_identity_decisions_per_batch`. A deleted batch
joins to no name, so its recorded detail names it. A batch
with no recorded batch-identity decision is not invented as
a zero, with no decision at all the median is undefined,
never zero, and no typical decision count is imposed.
Beside it, the printable register and every CSV row
(`median_all_batch_identity_decisions_per_actor`) show the
median recorded batch-identity decision count per named actor
across batches — the middle count, or the mean of the two
middle counts for an even actor count, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
decision with no recorded actor stays outside, an actor with
no recorded decision is not invented as a zero, no named
actor at all is undefined, never zero, and no typical
decision count is imposed.
A send-back can be recalled, its note edited, and rework answers can
be corrected again; every step stays in the history. **Delivery is
blocked while rework is open**, unless you explicitly exclude those
tasks on the delivery form.

Sources: the verified measure references are collected in
[sources.md](sources.md).
