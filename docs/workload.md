# Workload, load balance, acceptance decisions

This page explains assigned against completed work per labeler and the acceptance decisions register.

**Labeler workload.** The **Workload** page (top navigation) shows
assigned vs completed work per labeler across every batch, for the
assignments created in a date range **you** declare. There is no
default range, so nothing is counted or exported before you
declare it, and there is no sourced workload target, so no verdict
is computed. Completed means the assignment's current status is
submitted; pending, rework, and cancelled name the rest, so the
four add up to assigned. Each labeler row breaks down by batch.
Completion percent is completed / assigned; a labeler with no
assignments in the range is **undefined**, never 0. Overall
completion pools every assignment in the range, and beside it
the median labeler completion is the middle per-labeler percent
(the mean of the two middle percents for an even count; Hyndman
and Fan 1996, The American Statistician 50(4), 361-365, type 7
at p = 0.5) over labelers with assignments in the range only,
so one large assignment load cannot hide the typical labeler.
Both are undefined when nobody was assigned, and no completion
target is applied. Gold and excluded tasks never enter. The CSV
carries the declared range and the overall and median percents
on every row, one row per labeler and one per batch under it. The
printable sheet beside it carries the same range, rows, and
totals for paper or PDF, with prepared/reviewed signature lines;
without a declared range it refuses by name, like the CSV.

**Labeler load balance.** The **Labeler load** page (top
navigation) shows each labeler's open load — pending plus rework
assignments across every live batch — against a capacity **you**
declare, one `labeler=capacity` line per labeler. There is no
default or sourced capacity, so nobody is judged and nothing is
exported before you declare one; a labeler with no line stays
visible as **no capacity declared** with utilization
**undefined**, never 0, and a capacity of zero with open work is
over with utilization undefined. Headroom is capacity minus open
load; status is over, at capacity, or room. Each labeler's
share of the total open load is shown beside utilization,
undefined when nothing is open, with no target share assumed.
The median open load across the roster labelers — the middle
open load of the ordered loads, the mean of the two middle
values for an even count, after the NIST/SEMATECH e-Handbook
1.3.5.1 Measures of Location — is named beside the totals,
each labeler weighing equally including one with nothing open;
an empty roster is undefined, never 0, and no typical-load
target is assumed.
Submitted and
cancelled work is not load, gold and excluded tasks never enter,
and open assignments left in archived batches are named beside
the totals, never counted as load. The CSV carries one row per
labeler with pending, rework, open, capacity, headroom,
utilization percent, share of open load percent, median open
load, and status. The **Printable labeler load**
sheet carries the same report on one clean page to print, save as
PDF and sign; without declared capacities it refuses by name,
like the CSV.

Open a disagreement task, pick the final label, **write why**, and name
who adjudicated. The **Printable task page** shows the same task —
every answer current/original/history, the final with its provenance
and reason (or why there is none yet), cancelled annotations named
and never counted, and the exclusion state — as a clean page for
paper or PDF with no form, and its CSV carries one row per assignment
with the final on every row. Beside the assignment counts, the task
screen, the printable sheet, and every CSV row
(`median_annotations_per_submitted_assignment`) show the median
annotations per submitted assignment: the middle current annotation
count among the task's submitted assignments, each such assignment
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a pending or
withdrawn assignment stays outside rather than being invented as a
zero, with no submitted assignment it is undefined, never zero, and
no typical annotation count is imposed. The task's own history
also prints as a clean **Printable task history** sheet with a CSV beside it: the same
task events and final corrections as the task screen, newest event
first, withdrawn corrections named. Beside the event count, the
sheet and every CSV row (`median_task_events_per_actor`) show the
median task events per actor: the middle recorded event count per
actor named on this task, each such actor weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1); an event with no recorded actor
stays outside rather than being invented as a named actor, an actor
with no recorded event on this task is not invented as a zero, with
no named actor at all it is undefined, never 0, and no typical
event count is imposed. The reason is required: a final label with no reason
cannot be saved, and a reason over 50,000 characters is refused by
name with its length. A reason or adjudicator name typed with a
control character is refused by name, with its U+XXXX code, and
nothing is saved — it is never silently dropped or stored invisibly
(tab stays allowed, and line breaks stay allowed in the reason). A task excluded from delivery cannot be
adjudicated while excluded — undo the exclusion first, then decide
in the open, so un-excluding never silently activates a final. The
same holds for work: an excluded task gets no new assignments
(assignment names the excluded tasks it skipped), and submitting,
sending back, or reassigning work on an excluded task is refused by
name until the exclusion is undone.
Beside the batch screen's assignment links, a **Printable task exclusions** register (`/batch/<id>/exclusions/print`, CSV at `/batch/<id>/exclusions.csv`) lists every exclusion and un-exclusion decision newest first with who decided and why as recorded, from the same event log the batch screen shows, with the currently excluded count beside the event counts; printing it excludes nothing. Beside the register counts, the printable register and every CSV row (`median_exclusion_events_per_actor`) show the median exclusion events per actor in that batch: the middle recorded exclusion or un-exclusion event count per actor named in the register, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an event with no recorded actor stays outside the median, an actor with no recorded exclusion event is not invented as a zero, with no named actor at all it is undefined, never zero, and no typical exclusion event count is imposed. The **Printable exclusion decisions across batches** register (`/exclusion-decisions/print`, CSV at `/exclusion-decisions.csv`) lists every recorded exclusion and un-exclusion across batches as recorded, newest first, so who excluded a task or brought it back and why keeps its paper trace. The register and every CSV row (`median_exclusion_decisions_per_batch`) show the median recorded exclusion decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded exclusion decision is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. Beside it, on the printable register and every register CSV row (`median_all_exclusion_decisions_per_actor`), stands the median exclusion decisions per actor across batches: the middle recorded exclusion decision count per named actor across batches, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded actor stays outside, an actor with no recorded decision is not invented as a zero, and with no named actor at all the median is undefined, never 0.
Original answers are never overwritten. Agreed tasks
need no adjudication; their final label is marked **agreed**, not
adjudicated, and the screen refuses to adjudicate an agreed, single,
or unlabeled task — only a real disagreement (or changing an existing
adjudication) can be adjudicated. Labeler and label identity ignores
letter case, Unicode format characters, and whitespace spelling,
and names over 300 characters are refused with their length named. Changing an adjudication needs a new written reason, and
the previous final label and reason stay visible in the task history.
An adjudication can also be undone, returning the task to the
disagreement queue. Tasks with one finished label have no final label
until you **accept the single label as final** (on the task page, or
for all of them on the batch page; an excluded task is refused there
and skipped in bulk, and an acceptance reason over 50,000 characters
is refused by name with its length) — provenance is then shown
truthfully as **single-labeled**, never as agreed or adjudicated, and
the acceptance can be undone. Who accepts a single label, the written
acceptance reason, and who undoes an acceptance are read as typed: a
control character other than a tab (line breaks stay allowed in the
reason) is refused naming the field and its code, and nothing is
accepted or undone — the bulk door refuses a poisoned name or reason
even when no single label is eligible. The batch page's
Single-labeled tasks section links a printable accepted singles
register (`/batch/<id>/accepted-singles/print`, CSV at
`/batch/<id>/accepted-singles.csv`): every accepted single in
task order with its final, labeler, acceptor, written reason,
and when, from the same rows the delivery note counts; a single
nobody accepted is not listed, and printing accepts and undoes
nothing. The register and every CSV row
(`median_accepted_singles_per_acceptor`) show the median currently
accepted single count per named acceptor in the batch — the
middle count, or the mean of the two middle counts for an even
acceptor count, each such acceptor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); an accepted single with no recorded acceptor
stays outside, an acceptor with no accepted single in the batch
is not invented as a zero, no named acceptor at all is
undefined, never zero, and no typical accepted-single count is
imposed. The **Printable accepted singles across batches**
register (`/all-accepted-singles/print`, CSV at
`/all-accepted-singles.csv`) lists every currently accepted
single across batches as recorded, newest batch first, so who
accepted each single label and why keeps its paper trace. The
register and every CSV row
(`median_accepted_singles_per_batch`) show the median currently
accepted single count per batch named in the register — the
middle count, or the mean of the two middle counts for an even
batch count, each such batch weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a batch with no accepted single is not
invented as a zero, none at all is undefined, never zero, and
no typical accepted-single count is imposed. The register and
every CSV row (`median_all_accepted_singles_per_acceptor`) also
show the median currently accepted single count per named
acceptor across batches — the middle count, or the mean of the
two middle counts for an even acceptor count, each such acceptor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an accepted
single with no recorded acceptor stays outside, an acceptor with
no accepted single in the register is not invented as a zero, no
named acceptor at all is undefined, never zero, and no typical
accepted-single count is imposed. Beside
it, a printable undone acceptances register
(`/batch/<id>/undone-acceptances/print`, CSV at
`/batch/<id>/undone-acceptances.csv`) lists every undone
acceptance newest first with who undid it, from the same recorded
events as the batch screen's event log; printing it undoes
nothing. The register and every CSV row
(`median_undone_acceptances_per_actor`) show the median recorded
undone-acceptance count per named actor in the batch — the
middle count, or the mean of the two middle counts for an even
actor count, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); an undo with no recorded actor stays
outside, an actor with no recorded undo is not invented as a
zero, no named actor at all is undefined, never zero, and no
typical undone-acceptance count is imposed. Beside it, a printable acceptance decisions register
(`/batch/<id>/acceptance-decisions/print`, CSV at
`/batch/<id>/acceptance-decisions.csv`) lists every recorded
decision to accept a single label newest first with who accepted
it and the written reason, including one later undone, from the
same recorded events; printing it accepts and undoes nothing. The
register and every CSV row
(`median_acceptance_decisions_per_actor`) show the median recorded
acceptance count per named actor in the batch — the middle count,
or the mean of the two middle counts for an even actor count, each
such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
decision with no recorded actor stays outside, an actor with no
recorded acceptance is not invented as a zero, no named actor at
all is undefined, never zero, and no typical acceptance count is
imposed. The
**Printable acceptance decisions across batches** register
(`/acceptance-decisions/print`, CSV at
`/acceptance-decisions.csv`) lists every recorded acceptance and
undo across batches as recorded, newest first, so who accepted or
undid each single label and why keeps its paper trace. Beside the
register counts, on the batch screen, the printable register and
every register CSV row (`median_acceptance_decisions_per_batch`),
stands the median acceptance decisions per batch: the middle
recorded acceptance decision count per batch named in the
register, each such batch weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1). A batch with no recorded decision is not
invented as a zero; with no decision at all the median is
undefined, never 0, and no typical decision count is imposed.
Beside it, on the printable register and every register CSV row
(`median_all_acceptance_decisions_per_actor`), stands the median
acceptance decisions per actor across batches: the middle
recorded acceptance decision count per named actor across
batches, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1). A decision with no recorded actor stays
outside, an actor with no recorded decision is not invented as
a zero, and with no named actor at all the median is undefined,
never 0.

Sources: the verified references are collected in
[sources.md](sources.md).
