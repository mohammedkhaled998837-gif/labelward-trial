### 2. Assign, with a double-labeled subset

This page explains how tasks are assigned to labelers, including the
double-labeled subset you declare.

Add labelers on the **Labelers** page (names you type; no accounts). The same page links a **Printable labelers roster** — every labeler's standing (active, or left on the recorded left date — never the day the record was written — with the recorded reason and recorder), joined date, assignments and open (pending or rework) count on one clean page with no controls, ready to print or save as PDF and sign by hand — and the same roster rows download as CSV. Beside the assignment counts the screen, sheet, and every CSV row (`median_assignments_per_active_labeler`) carry the median assignments per active labeler: the middle assignment count over active labelers (mean of the two middle counts for an even count), each active labeler weighted equally including one holding no assignments, after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location. Labelers recorded as left stay out; with no active labeler it is undefined, never 0, and no typical workload is set for you. Beside it, the screen, sheet, and every CSV row (`median_open_assignments_per_active_labeler`) carry the median open assignments per active labeler: the middle open (pending or rework) count over active labelers (mean of the two middle counts for an even count), each active labeler weighted equally including one holding no open work, after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location. Labelers recorded as left stay out; with no active labeler it is undefined, never 0, and no typical open workload is set for you. Beside it, a **Printable labeler departures and reactivations** register (`/labelers/status-history/print`, CSV at `/labelers/status-history.csv`) lists every recorded departure and reactivation newest first with its detail as recorded; reactivating clears the leaving record from the roster, so the register keeps the trace, and printing it changes nothing. Beside the register counts, the printable register and every CSV row (`median_labeler_status_decisions_per_actor`) show the median labeler status decisions per actor: the middle recorded labeler departure/reactivation decision count per actor named in the register, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded actor stays outside the median, an actor with no recorded decision is not invented as a zero, with no named actor at all it is undefined, never 0, and no typical decision count is imposed.
A labeler name typed with a control character is refused by name,
with its U+XXXX code, on adding and on renaming, and nothing is
saved — it is never silently dropped or stored invisibly. The same
refusal covers the reason and the recorder typed when a labeler is
recorded as having left and when they return: a control character
in either is refused by name with its U+XXXX code and nothing
changes, while tab, line breaks in the reason, and Arabic pass
whole.
On the batch page, tick the labelers and **choose how many tasks are
double-labeled** — 0 is a choice, but it must be made; there is no
hidden default. Assignment fills the gaps: work that arrived with the
import is never duplicated or reassigned, tasks already double-labeled
count toward the overlap first, and the rest of the overlap subset is
spread evenly through the batch in import order. The chosen overlap
cannot later be shrunk below the tasks already double-labeled: that
refuses by name, naming the existing count and tasks, and the chosen
overlap stays as it was. The overlap count is read as typed: a
spelling that is not a plain whole number (such as `+2` or `1_0`), or
one carrying a control character, refuses by name naming the typed
value and assigns nothing; Arabic-Indic digits assign as the same
number. The batch's Assignment section also links a **Printable
batch assignments** register and its CSV: every assignment of the
batch task by task — labeler, primary or overlap, status, cited
instruction version — with counts by kind and status, on one clean
page with no form and no answer or final, ready to print or save
as PDF and sign by hand. Beside its counts, the printable
register and every CSV row (`median_batch_assignments_per_labeler`)
show the median assignment count per labeler named in the batch —
the middle count, or the mean of the two middle counts for an even
labeler count, each such labeler weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a labeler holding no assignment in the batch is
not invented as a zero, no assignment at all is undefined, never
zero, and no typical assignment count is imposed. Beside it, the
printable register and every CSV
row (`median_batch_assignments_per_task`) show the median
assignment count per task named in the batch — the middle count,
or the mean
of the two middle counts for an even task count, each such task
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a task
holding no assignment in the batch is not invented as a zero, no
assignment at all is undefined, never zero, and no typical
assignment count is imposed. The **Printable
assignments across
batches** register (`/all-assignments/print`, CSV at
`/all-assignments.csv`) lists every assignment across batches as
recorded, batch by batch in task order, so who has which task
keeps its paper trace. Beside its counts, the printable register
and every CSV row (`median_all_assignments_per_labeler`) show
the median assignments per labeler across batches: the middle
assignment count per labeler named in the register, each such
labeler weighted equally (the mean of the two middle counts for
an even labeler count; NIST/SEMATECH e-Handbook 1.3.5.1). A
labeler holding no assignment in the register is not invented
as a zero; with no assignment at all it is undefined, never
zero, and no typical assignment count is imposed. Beside it,
the printable register and every CSV
row (`median_all_assignments_per_batch`) show the median
assignments per batch across batches: the middle assignment
count per batch named in the register, each such batch
weighted equally (the mean of the two middle counts for an
even batch count; NIST/SEMATECH e-Handbook 1.3.5.1). A batch
holding no assignment in the register is not invented as a
zero; with no assignment at all it is undefined, never zero,
and no typical assignment count is imposed. Beside it, a **Printable removed assignments** register (`/batch/<id>/removed-assignments/print`, CSV at `/batch/<id>/removed-assignments.csv`) lists every removed pending assignment newest first with its detail as recorded, from the same event log the batch screen shows; printing it removes nothing. Beside its total on the batch screen and the printable register, and as the last column of every CSV row (`median_removed_assignments_per_task`), stands the median removed assignments per task in the batch: the middle recorded removal count per task with a recorded removal, or the mean of the two middle counts for an even task count, each such task weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a task with no recorded removal stays outside rather than being invented as a zero, a removal with no task id is excluded, with no removals at all it is undefined, never zero, and no typical removal count is imposed. Beside it, a **Printable withdrawn labels** register (`/batch/<id>/withdrawn-labels/print`, CSV at `/batch/<id>/withdrawn-labels.csv`) lists every withdrawn submitted label newest first with its detail as recorded, from the same event log; the withdrawn answer stays in history and printing it withdraws nothing. The register and every CSV row (`median_withdrawn_labels_per_actor`) show the median recorded withdrawal count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a withdrawal with no recorded actor stays outside, an actor with no recorded withdrawal is not invented as a zero, no named actor at all is undefined, never zero, and no typical withdrawal count is imposed. The **Printable withdrawn-label decisions across batches** register (`/withdrawn-label-decisions/print`, CSV at `/withdrawn-label-decisions.csv`) lists every recorded label withdrawal across batches as recorded, newest first, so who withdrew each submitted label keeps its paper trace. The register and every CSV row (`median_withdrawn_label_decisions_per_batch`) show the median recorded withdrawn-label decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded withdrawal is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_withdrawn_label_decisions_per_actor`) show the median recorded withdrawn-label decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. Beside it, a **Printable reassigned assignments** register (`/batch/<id>/reassigned-assignments/print`, CSV at `/batch/<id>/reassigned-assignments.csv`) lists every reassigned pending assignment newest first with its detail as recorded, from the same event log the batch screen shows; printing it reassigns nothing. Beside its counts, the printable register and every CSV row (`median_reassigned_assignments_per_actor`) show the median reassigned assignments per actor: the middle recorded reassignment count per actor named in the register, each such actor weighted equally (the mean of the two middle counts for an even actor count; NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location). A reassignment with no recorded actor stays outside the median rather than being invented as a named actor, and an actor with no recorded reassignment is not invented as a zero; with no named actor at all the median is undefined, never zero, and no typical reassignment count is imposed. The **Printable reassignment decisions across batches** register (`/reassignment-decisions/print`, CSV at `/reassignment-decisions.csv`) lists every recorded reassignment and removal across batches as recorded, newest first, so who moved or removed pending work keeps its paper trace. The register and every CSV row (`median_reassignment_decisions_per_batch`) show the median recorded reassignment decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded reassignment decision is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. Beside it, on the printable register and every register CSV row (`median_all_reassignment_decisions_per_actor`), stands the median reassignment decisions per actor across batches: the middle recorded reassignment decision count per named actor across batches, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, and with no named actor at all the median is undefined, never 0. The **Printable final corrections** register (`/batch/<id>/final-corrections/print`, CSV at `/batch/<id>/final-corrections.csv`) lists every correction to a delivered final in the batch with who corrected it and why, including a withdrawn correction named as withdrawn, from the same rows as the batch screen. Beside its counts, the printable register and every CSV row (`median_final_corrections_per_actor`) show the median recorded final-correction count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a correction with no recorded actor stays outside, an actor with no recorded correction is not invented as a zero, no named actor at all is undefined, never zero, and no typical correction count is imposed. Beside the final corrections, a **Printable adjudications** register (`/batch/<id>/adjudications/print`, CSV at `/batch/<id>/adjudications.csv`) lists every adjudication decision newest first with the final, reason, and any previous final it changed from as recorded, from the same event log the batch screen shows; printing it adjudicates nothing. Beside the register counts, the printable register and every CSV row (`median_adjudications_per_actor`) show the median adjudications per actor in that batch: the middle recorded adjudication count per actor named in the register, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside the median, an actor with no recorded adjudication is not invented as a zero, with no named actor at all it is undefined, never zero, and no typical adjudication count is imposed. Beside it, a **Printable undone adjudications** register (`/batch/<id>/undone-adjudications/print`, CSV at `/batch/<id>/undone-adjudications.csv`) lists every adjudication undone newest first with the previous final and reason as recorded, from the same event log the batch screen shows; printing it undoes nothing. The register and every CSV row (`median_undone_adjudications_per_actor`) show the median recorded adjudication undo count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an undo with no recorded actor stays outside, an actor with no recorded undo is not invented as a zero, no named actor at all is undefined, never zero, and no typical undo count is imposed. The **Printable adjudication decisions across batches** register (`/adjudication-decisions/print`, CSV at `/adjudication-decisions.csv`) lists every recorded adjudication and undo across batches as recorded, newest first, so who decided or undid each final and why keeps its paper trace. Beside the register counts, on the batch screen, the printable register and every register CSV row (`median_adjudication_decisions_per_batch`), stands the median adjudication decisions per batch: the middle recorded adjudication decision count per batch named in the register, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no recorded decision is not invented as a zero; with no decision at all the median is undefined, never 0, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_adjudication_decisions_per_actor`) show the median recorded adjudication decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. Beside it, a **Printable rework note edits** register (`/batch/<id>/rework-note-edits/print`, CSV at `/batch/<id>/rework-note-edits.csv`) lists every edited send-back note newest first with the note before and after as recorded, from the same event log; printing it edits nothing. The register and every CSV row (`median_rework_note_edits_per_actor`) show the median recorded rework note edit count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an edit with no recorded actor stays outside, an actor with no recorded edit is not invented as a zero, no named actor at all is undefined, never zero, and no typical rework note edit count is imposed. The **Printable rework-note decisions across batches** register (`/rework-note-decisions/print`, CSV at `/rework-note-decisions.csv`) lists every recorded send-back note edit across batches as recorded, newest first, so who edited each note keeps its paper trace. The register and every CSV row (`median_rework_note_decisions_per_batch`) show the median recorded rework-note decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded rework-note decision is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_rework_note_decisions_per_actor`) show the median recorded rework-note decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. Beside it, a **Printable recalled send-backs** register (`/batch/<id>/recalled-send-backs/print`, CSV at `/batch/<id>/recalled-send-backs.csv`) lists every recalled send-back newest first with its detail as recorded, from the same event log the batch screen shows; printing it recalls nothing. The register and every CSV row (`median_recalled_send_backs_per_actor`) show the median recorded recall count per named actor in the batch — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a recall with no recorded actor stays outside, an actor with no recorded recall is not invented as a zero, no named actor at all is undefined, never zero, and no typical recall count is imposed. Beside it, a **Printable send-backs** register (`/batch/<id>/send-backs/print`, CSV at `/batch/<id>/send-backs.csv`) lists every send-back newest first with its detail as recorded, from the same event log the batch screen shows; printing it sends nothing back. Beside its counts, the printable register and every CSV row (`median_send_backs_per_actor`) show the median send-backs per actor: the middle recorded send-back count per actor named in the register, each such actor weighted equally (the mean of the two middle counts for an even actor count; NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location). A send-back with no recorded actor stays outside the median rather than being invented as a named actor, and an actor with no recorded send-back is not invented as a zero; with no named actor at all the median is undefined, never zero, and no typical send-back count is imposed. The **Printable send-back decisions across batches** register (`/send-back-decisions/print`, CSV at `/send-back-decisions.csv`) lists every recorded send-back and recall across batches as recorded, newest first, so who sent work back or recalled it and why keeps its paper trace. The register and every CSV row (`median_send_back_decisions_per_batch`) show the median recorded send-back decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded send-back decision is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_send_back_decisions_per_actor`) show the median recorded send-back decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. The **Printable review verdict decisions across batches** register (`/review-verdict-decisions/print`, CSV at `/review-verdict-decisions.csv`) lists every recorded review verdict and clear across batches as recorded, newest first, so who recorded or cleared each verdict keeps its paper trace. Beside the register counts, the printable register and every CSV row (`median_review_verdict_decisions_per_batch`) show the median review verdict decisions per batch: the middle recorded review verdict decision count per batch named in the register, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded decision is not invented as a zero, with no decision at all it is undefined, never 0, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_review_verdict_decisions_per_actor`) show the median recorded review verdict decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed. Record ids carried by screen forms (the ticked labelers
here, and the labeler/project/report ids on other forms) are read
the same way: a spelling that is not plain whole digits, such as
`1_0` for id 10, refuses by name and acts on no record. The batch page shows
who has what; each labeler's queue (Labelers page → their name) shows
only their own work — on a double-labeled task, a labeler never sees
the other labeler's answer before submitting their own. The queue
page also links a **Printable labeler report**: that labeler's
standing (active, or left with the recorded reason) and their
assignments by current status overall and per batch on one clean
page with no controls, ready to print or save as PDF and sign by
hand, and the same report downloads as CSV. It reads the same
record and queue as the labeler screen, the submitted share is
undefined when nothing is assigned (never 0), and the program sets
no grade, pass bar or ranking from these numbers. The queue screen,
printable report, and report CSV also show the median assignments
per batch for that labeler beside the assignment total (CSV column
`median_assignments_per_batch` on every row): the middle per-batch
assignment count, or the mean of the two middle counts for an even
number of batches, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Every batch with
at least one assignment for the labeler counts once; no assignments
means undefined (blank in CSV), never 0, and no typical batch size
is set. The queue
page also links a **Printable labeler queue** sheet and its CSV:
that labeler's own assignments task by task in queue
order (rework first, then pending, then the rest) on one clean
page with no form, blind like the queue screen — never another
labeler's name or answer. The queue screen, printable queue sheet,
and every queue CSV row also show the median open assignments per
batch for that labeler beside the open total (CSV column
`median_open_assignments_per_batch` on every row): the middle open
count (pending plus rework) per batch in the queue, or the mean of
the two middle counts for an even number of batches, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location. Every batch in the queue counts once, including a
batch with nothing open at its recorded zero; no assignments means
undefined (header-only CSV), never 0, and no typical open count is
set. A labeler
opens a task from their queue, picks a label (or enters boxes, one per
line as `label,x,y,width,height`, for detection batches), and submits.
The assignment screen also links a **Printable assignment sheet** —
that labeler's own task, status, answer current/original/history and
any open send-back on one clean page with no form, ready to print or
save as PDF and sign by hand — and the same assignment downloads as
CSV; both read the same assignment as the screen and stay blind, so
no other labeler's answer and no final ever appear on them.
A box coordinate typed in a spelling that is not a plain
number (such as `1_0` or `1e2`), or one carrying a control
character, refuses by name naming the typed coordinate and
saves nothing;
Arabic-Indic digits and a plain decimal fraction parse as the same
number.
Submitting again corrects the label; the previous answer stays in the
task history. A label spelled as a look-alike of a set label (letter
case, a format character, whitespace spelling) is stored under the
set's spelling on submit and on adjudication, exactly as at import;
only a label with no look-alike in the set is refused by name. A label can also be withdrawn from the task page in the
queue, returning the task to the queue as unlabeled.

Sources: the verified measure references are collected in
[sources.md](sources.md).
