# Delivery checklist, feedback, guideline, turnaround, archive

This page explains the delivery checklist, client feedback, guideline versions, turnaround, and archiving for a batch.

**Delivery checklist.** The batch's **Delivery checklist** page
lets the leader declare the items this delivery needs — item,
owner, and due date written by the leader, each plainly
**done** (with the done date and who did it) or **missing**.
No checklist is imposed and no state is preselected. The batch
is ready to
deliver only when at least one standing item is declared and
every standing item is done; the done share is **undefined**,
never 0, when nothing is declared, and missing items are named.
Items can be corrected, withdrawn, and restored from the screen
with a reason, withdrawn items are named beside the totals, the
same standing item twice is refused, and the CSV download
carries every item with the standing/done/missing counts, the
done share, the median signed done-versus-due days of standing
done items (done date minus the leader's own due date, negative
is early; NIST/SEMATECH e-Handbook 1.3.5.1; **undefined** when
no standing item is done), and the ready verdict. The printable sheet
carries the same report on clean paper with signature lines and no form.
The **Printable delivery checklist decisions** register and its
CSV read the same history rows the item corrections, withdrawals,
and restores recorded across every batch, newest first, so who
decided what and why stays on paper. The register and every CSV
row (`median_delivery_checklist_decisions_per_batch`) show the
median recorded delivery checklist decision count per batch named
in the register — the middle count, or the mean of the two middle
counts for an even batch count, each such batch weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no
recorded delivery checklist decision is not invented as a zero,
no decision at all is undefined, never zero, and no typical
decision count is imposed. The register and every CSV
row (`median_all_delivery_checklist_decisions_per_actor`) also
show the median recorded delivery checklist decision count per
named
actor across batches, each such actor weighted equally; a decision
with no recorded actor stays outside the median, an actor with no
recorded decision is not invented as a zero, and no named actor at
all is undefined, never zero.

**Client feedback.** The batch's **Client feedback** page records
what the client sent back on a delivered batch — reference,
received date, and summary as written, with the severity the
leader records plainly as **minor**, **major**, or **blocking**;
nothing is preselected and no response deadline is invented.
Each item is **open** or **addressed**; addressed carries the
date, who answered, and the response sent, and feedback cannot
be addressed before it was received. Open items are counted by
severity and named, the addressed share is **undefined**, never
0, when no feedback is recorded, items can be corrected,
withdrawn, and restored from the screen with a reason, the same
standing reference twice is refused, and the CSV download
carries every item with the standing/open/addressed counts, the
addressed share, the median days to address (addressed date minus
received date over standing addressed items, undefined when none
is addressed), and the open count per severity. The printable
sheet carries the same report on clean paper with signature
lines and no form. The **Printable client feedback decisions**
register (`/client-feedback/decisions/print`, CSV at
`/client-feedback/decisions.csv`) lists every recorded correction,
withdrawal, and restore across batches as recorded, newest first,
so who changed each item and why keeps its paper trace. The register
and every CSV row (`median_client_feedback_decisions_per_batch`) show
the median recorded client feedback decision count per batch named in
the register — the middle count, or the mean of the two middle counts
for an even batch count, each such batch weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no
recorded client feedback decision is not invented as a zero,
no decision at all is undefined, never zero, and no typical
decision count is imposed. The register and every CSV
row (`median_all_client_feedback_decisions_per_actor`) also
show the median recorded client feedback decision count per
named actor across batches — the middle count, or the mean of
the two middle counts for an even actor count, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
decision with no recorded actor stays outside with no actor
invented, an actor with no
recorded decision is not invented as a zero, no named actor at
all is undefined, never zero, and no typical decision count is
imposed.

**Guideline version.** The batch's **Guideline version** page
records which guideline version the batch is on — the version
label, the date it takes effect, and what changed — and each
assigned labeler's acknowledgement, plainly **pending** or
**acknowledged**; nothing is preselected and no acknowledgement
deadline is invented. An acknowledgement for someone with no
assignment in the batch is refused by name, an acknowledged
version carries its date and cannot predate the effective date,
and the current version is the standing one with the latest
effective date. Pending labelers are named — an explicit pending
and no acknowledgement at all both count — the acknowledged
share is **undefined**, never 0, when no version is recorded or
nobody is assigned, and beside it stands the **median days to
acknowledge** the current version (acknowledgement date minus
effective date over its standing acknowledged acknowledgements,
the middle value or the mean of the two middle values,
NIST/SEMATECH e-Handbook 1.3.5.1), undefined when nobody has
acknowledged it yet; versions and acknowledgements can be
corrected, withdrawn, and restored from the screen with a reason,
withdrawing the current version falls back to the previous
standing one, the same standing version label or acknowledgement
twice is refused, and the CSV download carries every version and
acknowledgement with the assigned/acknowledged/pending counts,
the acknowledged share, and the median days to acknowledge. The printable sheet beside it carries the
same versions, acknowledgements, and counts for paper or PDF, with
prepared/reviewed signature lines and no form. The **Printable
guideline decisions** register beside it lists every version and
acknowledgement corrected, withdrawn, and restored across all
batches, newest first, with the same rows as CSV. Beside the
register counts, the printable register and every CSV
row (`median_guideline_decisions_per_batch`) show the median
guideline decisions per batch: the middle recorded guideline
version/acknowledgement decision count per batch named in the
register, each such batch weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a batch with no recorded guideline decision
is not invented as a zero, with no decision at all it is
undefined, never 0, and no typical decision count is imposed.
Beside it, the printable register and every CSV
row (`median_all_guideline_decisions_per_actor`) show the
median guideline decisions per actor across batches: the middle
recorded
guideline version/acknowledgement decision count per named actor
across batches, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a decision with no recorded actor stays
outside, an actor with no recorded decision is not invented as a
zero, with no named actor at all it is undefined, never 0, and no
typical decision count is imposed.

**Review turnaround.** The batch's **Review turnaround** page
lets the QA lead declare how many days a review packet may take —
the target, its basis, who decided it, and the date it takes
effect; nothing is preselected and no target is invented. Each
packet is recorded plainly **pending** or **reviewed** with its
ready date, reviewed date, and reviewer; turnaround is reviewed
date minus ready date in days, and each packet is judged by
the target in effect on its ready date, so declaring a tighter
target from next month never re-judges this month's packets. Pending and over-target packets are
named beside their counts, the share within target is
**undefined**, never 0, when no target stands or nothing has been
reviewed yet, and the average, median, and longest turnaround
stand beside the counts; the median is undefined when nothing has
been reviewed. A reviewed packet cannot predate its ready date, a
pending packet cannot carry a reviewed date, the same standing
packet twice is refused, targets and packets can be corrected,
withdrawn, and restored from the screen with a reason, an archived
batch refuses these writes, and the CSV download carries every
packet with its verdict and the target it was judged against. The
**Printable review turnaround sheet** prints the same report —
target and basis, counts, share, average, median, longest, pending and
over-target packets named, withdrawn packets and targets named
beside the totals — on a clean page with signature lines and no
form. A printable review turnaround decisions register with CSV
keeps every target and packet correction, withdrawal and restore
with who made it and why, newest first. The register and every
CSV row (`median_review_sla_decisions_per_batch`) show the median
recorded review turnaround decision count per batch named in the
register — the middle count, or the mean of the two middle counts
for an even batch count, each such batch weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no
recorded review turnaround decision is not invented as a zero,
a decision whose batch is no longer named stays outside rather
than being gathered under an invented batch, no named batch at
all is undefined, never zero, and no typical decision count is
imposed. The register and every CSV
row (`median_all_review_sla_decisions_per_actor`) also show
the median recorded review turnaround decision count per named
actor across batches — the middle count, or the mean of the
two middle counts for an even actor count, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
decision with no recorded actor stays outside rather than
being invented as a named actor,
an actor with no recorded decision is not invented as a zero, no
named actor at all is undefined, never zero, and no typical
decision count is imposed.

**Archive a finished batch.** The batch's **Archive finished
batch** page shows tasks, final, excluded, and unfinished counts,
and beside them the finished share: final plus excluded over all
tasks, two decimals half-up, on the screen, the printable sheet,
and the CSV (`finished_percent`). With no tasks the finished
share is undefined, never 0, and no finished-share target is set
for you.
A batch can be archived only when every task is finished — final
or excluded, none unfinished — with who archives it and why
written by you; there is no invented retention period. While
archived the batch is read-only: its screens and exports stay
readable, but assigning, labeling, adjudicating, excluding or
un-excluding, withdrawing a label, editing a rework note, gold,
renaming, undoing an adjudication or acceptance, accepting singles,
sending work back or recalling a send-back, removing a pending
assignment, rework queue entries, client feedback, item notes,
quality gate entries, guideline versions and acknowledgements,
attaching or detaching instructions, changing its project (assign,
project merge, project unmerge), review samples (draw, verdict, clear
verdict, cancel, restore), and span review entries (add, correct,
answer, reopen, withdraw, restore) are refused naming the archive, so a closed batch
cannot quietly change after delivery. Restoring it from the same
page needs a name and a reason and is recorded the same way. The
CSV download carries the counts and the archive state. A printable
sheet of the same state (signature lines, no form; an archived
batch prints named archived with who and why) is linked from the
page. The **Printable archive decisions**
register (`/batch/<id>/archive-history/print`, CSV at
`/batch/<id>/archive-history.csv`) lists every recorded archive
and restore decision newest first with who decided it, reading
the same batch-archived / batch-restored events as the batch
screen's event log, so a decision later superseded stays on
record. Beside its counts, the printable register and every CSV
row (`median_archive_history_decisions_per_actor`) show the
median archive decisions per actor in that batch: the middle
recorded archive/restore decision count per actor named in the
register, or the mean of the two middle counts for an even actor
count, each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a decision with no recorded actor stays outside the
median, an actor with no recorded decision is not invented as a
zero, with no named actor at all it is undefined, never zero,
and no typical decision count is imposed. The **Printable
batch-archive decisions across batches**
register (`/batch-archive-decisions/print`, CSV at
`/batch-archive-decisions.csv`) lists every recorded batch archive
and restore across batches as recorded, newest first, so who
archived or restored each batch and why keeps its paper trace.
Beside the register, the batch archive screen, the printable
register and every CSV row (`median_decisions_per_batch`) show
the median decisions per batch: the middle recorded
archive/restore decision count per batch named in the register,
each such batch weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a batch with no recorded decision is not invented as
a zero, with no decision at all it is undefined, never 0, and
no typical decision count is imposed. Beside it, the printable
register and every CSV
row (`median_all_archive_decisions_per_actor`) show the median
archive decisions per actor across batches: the middle recorded
archive/restore decision count per named actor across batches,
or the mean of the two middle counts for an even actor count,
each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a decision with no recorded actor stays outside the
median, an actor with no recorded decision is not invented as a
zero, with no named actor at all it is undefined, never zero,
and no typical decision count is imposed.
The **Printable previous answers**
register (`/batch/<id>/previous-answers/print`, CSV at
`/batch/<id>/previous-answers.csv`) lists every answer replaced
by a later submission newest first with its task, labeler, and
note as recorded, reading the same archived previous answers
submit() recorded, so a replaced answer stays on record while
the batch screen shows current answers only. Beside its count,
the printable register and every CSV
row (`median_previous_answers_per_labeler`) show the median
previous answers per labeler in this batch: the middle
recorded
previous-answer count per labeler named in the register, each
such labeler weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a previous answer with no recorded labeler name stays
outside the median, a labeler with no recorded previous answer
is not invented as a zero, with no named labeler at all it is
undefined, never 0, and no typical previous-answer count is
imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
