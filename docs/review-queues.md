# Span review, rework queue, calibration, quality gate

This page explains the span review and rework queues, calibration, and the quality gate.

**Span review queue.** The batch's **Span review queue** page lists
only tasks whose span sets differ — at least two labelers marked
spans and their (label, start, end) sets are not identical, the same
exact-span rule as text span agreement above (Label Studio labels
results, https://labelstud.io/tags/labels.html); identical sets and
tasks with fewer than two span answers never enter. The leader
assigns one to a named reviewer with the assigned date and what to
check; nothing is preselected and no deadline is invented. Each
entry is **open** or **done**; done carries the done date, who did
it, and a done note, and review cannot be done before it was
assigned. The same standing task and reviewer twice is refused,
open entries are counted by reviewer and named by task, the done
share is **undefined**, never 0, when nothing is assigned, and
beside it the median days to finish of the standing done
entries (done date minus assigned date, the middle value after the
NIST/SEMATECH e-Handbook 1.3.5.1; **undefined** when nothing is
done, never 0, and no finish-time target is invented), entries
can be corrected, withdrawn, and restored from the screen with a
reason, an archived batch refuses span review writes until it is
restored, and the CSV download carries every entry with the span
answers and the standing/open/done counts, the done share, and
the median days to finish on every row. The
**Printable span review sheet** linked from the queue is the same
report as a clean paper/PDF page — candidates, counts, done share,
median days to finish,
open by reviewer, and every entry with withdrawn named — with no
forms, so the printed sheet cannot disagree with the screen. The
**Printable span review decisions**
register (`/span-review/decisions/print`, CSV at
`/span-review/decisions.csv`) lists every recorded correction,
withdrawal, and restore across batches as recorded, newest first,
so who changed each entry and why keeps its paper trace. Beside
the register counts, the printable register and every CSV
row (`median_span_review_decisions_per_batch`) show the median span
review decisions per batch: the middle recorded correction,
withdrawal, and restore decision count per batch named in the
register, each such batch weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1). A batch with no recorded decision is not
invented as a zero, with no decision at all it is undefined,
never 0, and no typical decision count is imposed. Beside the
register counts, the printable register and every CSV
row (`median_all_span_review_decisions_per_actor`) also show the
median span review decisions per named actor across batches: the
middle recorded correction, withdrawal, and restore decision
count per named actor across batches, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
recorded actor stays outside the median with no actor invented
for it, an actor with no recorded decision is not invented as a
zero, with no named actor at all it is undefined, never 0, and
no typical decision count is imposed.

**Rework queue.** The batch's **Rework queue** page lists only
adjudicated disagreements — a task whose answers disagreed and whose
final label was adjudicated; agreed or unadjudicated tasks never
enter. The leader assigns one to a named person with the assigned
date and what to redo; nothing is preselected and no deadline is
invented. Each entry is **open** or **done**; done carries the done
date, who did it, and a done note, and rework cannot be done before
it was assigned. The same standing task and assignee twice is
refused, open entries are counted by assignee and named by task, the
done share is **undefined**, never 0, when nothing is assigned,
and beside it the median days to finish of the standing done
entries (done date minus assigned date) is **undefined**, never
0, when nothing is done, with no finish-time target invented;
entries can be corrected, withdrawn, and restored from the screen
with a reason, and the CSV download carries every entry with the
standing/open/done counts, the done share, and the median days to
finish. The **Printable
rework queue sheet** linked from the queue is the same report as
a clean paper/PDF page — counts, done share, median days to
finish, open by assignee,
open tasks named, and every entry with withdrawn named — with no
forms, so the printed sheet cannot disagree with the screen. The
**Printable rework queue decisions**
register (`/rework-queue/decisions/print`, CSV at
`/rework-queue/decisions.csv`) lists every recorded correction,
withdrawal, and restore across batches as recorded, newest first,
so who changed each entry and why keeps its paper trace. The
register and every CSV
row (`median_rework_queue_decisions_per_batch`) show the median
recorded rework queue decision count per batch named in the
register — the middle count, or the mean of the two middle
counts for an even batch count, each such batch weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded
rework queue decision is not invented as a zero, no decision at
all is undefined, never zero, and no typical decision count is
imposed.
The register and every CSV
row (`median_all_rework_queue_decisions_per_actor`) also show the
median recorded rework queue decision count per named actor
across batches — the middle count, or the mean of the two
middle counts for an even actor count, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no
recorded actor stays outside the median, an actor with no
recorded decision is not invented as a zero, no named actor at
all is undefined, never zero, and no typical decision count is
imposed.

**Calibration.** The batch's **Calibration** page records each task
discussed in a calibration session: session reference, date, and
facilitator are yours, and the outcome is explicit — **consensus**
carries the agreed label, a task still **discussing** cannot carry
one; nothing is preselected and no target share is invented. The
same standing session and task twice is refused, still-discussing
tasks are named, the consensus share is **undefined**, never 0, when
nothing stands, each standing session also shows its own consensus
share beside the batch share (screen, printable sheet, and CSV
columns `session_standing`, `session_consensus`,
`session_discussing`, `session_percent_consensus`) so a session that
never agreed is not averaged away, and the median session consensus share (CSV column `median_session_percent_consensus`, undefined when no session stands) weights every standing session equally beside the entry-weighted batch share, and the median session entries (CSV column `median_session_entries`) is the middle standing-entry count across standing sessions (the mean of the two middle counts for an even number of sessions, after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location), every standing session weighing equally beside the standing total, a session whose entries are all withdrawn staying out, undefined when no session stands, and no session size set as a target, with the session consensus quartiles and interquartile range beside it (inclusive linear interpolation, Hyndman & Fan 1996, type 7; CSV columns `q1_session_percent_consensus`, `q3_session_percent_consensus`, `iqr_session_percent_consensus`; one standing session has a real IQR of 0.00 and no spread target is set), and calibration coverage shows
the distinct tasks with a standing entry over every task in the
batch (a task discussed in more than one standing session counts
once, withdrawn entries do not count, no coverage target is set,
and a batch with no tasks is **undefined**; screen, printable
sheet, and CSV columns `tasks_discussed`, `batch_tasks`,
`percent_tasks_discussed`), entries can be corrected, withdrawn, and restored
from the screen with a reason, an archived batch refuses calibration
writes until it is restored, the CSV download carries every
entry with the standing/consensus/discussing counts and the share,
and a printable calibration sheet shows the same record (signature
lines, no form; an archived batch prints named archived), and a printable calibration decisions register with CSV keeps every correction, withdrawal and restore with who made it and why, newest first. The register and every CSV row (`median_calibration_decisions_per_batch`) show the median recorded calibration decision count per batch named in the register — the middle count, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded calibration decision is not invented as a zero, no decision at all is undefined, never zero, and no typical decision count is imposed. The register and every CSV row (`median_all_calibration_decisions_per_actor`) also show the median recorded calibration decision count per named actor across batches — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside the median, an actor with no recorded decision is not invented as a zero, no named actor at all is undefined, never zero, and no typical decision count is imposed.

**Quality gate.** The batch's **Quality gate** page records a
delivery verdict: you choose the basis — agreement (agreed over
compared double-labeled tasks) or completion (final or excluded
over non-gold tasks) — and the threshold percent; nothing is
preselected and no threshold is invented. At the threshold
passes, below it fails, and a zero denominator is **undefined**,
never a pass. Each gate also shows its margin — the observed
percent minus your threshold, in percentage points, undefined
when the observed percent is — so how far a verdict sits from
your bar is named beside it. Beside the pass/fail counts, the
median margin is the middle signed observed-minus-threshold
value in percentage points over standing gates with a defined
observed percent (mean of the two middle values for an even
count, NIST/SEMATECH e-Handbook 1.3.5.1; CSV column
`median_margin_points` in every row); withdrawn and undefined
gates stay out, and with none defined it is undefined, never 0.
One standing gate per basis; gates can be corrected, withdrawn,
and restored from the screen with a reason, and the CSV carries
threshold, observed percent with its counts, margin, and
verdict. This batch verdict is distinct from the per-labeler
quality bar that sends individual work back. The **Printable
quality gate sheet** linked from the gate page is the same report
as a clean paper/PDF page — counts and every gate with withdrawn
named — with no forms, so the printed verdict cannot disagree with
the screen. The **Printable quality gate decisions**
register (`/quality-gate/decisions/print`, CSV at
`/quality-gate/decisions.csv`) lists every recorded correction,
withdrawal, and restore across batches as recorded, newest first,
so who changed each gate and why keeps its paper trace. Beside
its counts it shows the median quality gate decisions per batch:
the middle recorded correction/withdrawal/restore decision count
per batch named in the register, each such batch weighted
equally (the mean of the two middle counts for an even count;
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location), on every CSV row as
`median_quality_gate_decisions_per_batch`. A batch with no
recorded quality gate decision is not invented as a zero, with
no decision at all the median is undefined, never zero, and no
typical decision count is imposed.
The register and every CSV
row (`median_all_quality_gate_decisions_per_actor`) also show the
median recorded quality gate decision count per named actor
across batches — the middle count, or the mean of the two middle
counts for an even actor count, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded
actor stays outside with no actor invented, an actor with no
recorded decision is not invented as a zero, no named actor at
all is undefined, never zero, and no typical decision count is
imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
