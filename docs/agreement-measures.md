# Pair matrix, Fleiss, per-label agreement, revisions, event log

This page explains the pair matrix, Fleiss' kappa, per-label agreement, revisions, and the event log.

**Labeler pair matrix.** The batch's **Labeler pair matrix** page
shows every pair of labelers in the batch over current answers —
agreed/compared, raw agreement, Cohen's kappa (Cohen 1960,
https://doi.org/10.1177/001316446002000104), and Scott's
pi (Scott 1955, https://doi.org/10.1086/266577; chance agreement
from the pooled marginals of both labelers, where kappa uses each
labeler's own), and the Brennan-Prediger
coefficient (Brennan & Prediger 1981,
https://doi.org/10.1177/001316448104100307; chance agreement fixed
at 1/q for the q categories in the batch label set, including
labels nobody used yet, so a dominant label cannot deflate it the
way kappa's marginals can; undefined with no compared pairs or a
single-category label set), and Gwet's AC1 (Gwet 2008,
https://doi.org/10.1348/000711006X126600; chance agreement
sum pi_k(1-pi_k)/(q-1) from the pooled category shares over the
same q, so the chance term shrinks when one label dominates
instead of inflating the way kappa's does; undefined with no
compared pairs or a single-category label set, and a real 1.0
when every compared pair agrees on one label) — in a grid and
one row
per pair, with a CSV download of the same rows and a printable
sheet of the same matrix (signature lines, no form; an archived
batch prints named archived). The median raw agreement is the
middle agreed/compared value of the pairs that compared at
least one task (mean of the two middle values for an even
count), each pair weighted equally however many tasks it
compared (NIST/SEMATECH e-Handbook 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm);
pairs that never compared stay out, and with no compared pair
it is undefined, never zero. A pair that never
shared a finished task stays in the matrix with compared 0 and its
measures undefined, never 0 or 1; kappa is likewise undefined when
there is no variation to correct for, with the counts beside it.
Beside the matrix, the median kappa is the middle defined pair
kappa (the mean of the two middle values for an even count), after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location, on the page, the printable sheet and every
CSV row; pairs with undefined kappa stay out of it, and with none
defined it is undefined, never 0. No
pass/fail band is applied. A detection batch is refused by name:
kappa is over labels, and box agreement has its own page.
**Fleiss' kappa.** The batch's **Fleiss' kappa** page shows
chance-corrected agreement across three or more labelers rating
the same tasks (Fleiss 1971, https://doi.org/10.1037/h0031619),
over current answers: tasks included, observed agreement,
expected agreement by chance, kappa, and assignments per label,
with a CSV download of the same numbers and a printable sheet of
the same report (signature lines, no form; an archived batch
prints named archived). Fleiss fixed the number
of raters per task; here each task's agreement uses its own rater
count, because a real batch varies, and the page says so. Only
tasks with three or more current label answers enter; tasks with
fewer and excluded tasks are counted beside the result, and gold
tasks never enter. Kappa is **undefined**, never 0 or 1, when no
task qualifies or every included answer carries the same label.
Beside it the page shows **Randolph's free-marginal multirater
kappa** (Randolph 2005, ERIC ED490661,
<https://files.eric.ed.gov/fulltext/ED490661.pdf>): the same
observed agreement, expected agreement 1/q with q the number of
categories in the label set including one nobody used,
so (observed - 1/q) / (1 - 1/q), with q shown beside it;
undefined when no task qualifies or q is below 2. Beside both,
**Conger's
kappa** (Conger 1980,
<https://doi.org/10.1037/0033-2909.88.2.322>) keeps the same
observed agreement but averages chance agreement over labeler
pairs from each labeler's own category proportions instead of
pooling them the way Fleiss does; it needs a fixed panel, so it
is undefined unless the same three or more labelers rated every
included task, with the panel size and its expected agreement
shown beside it, and undefined when that expected agreement
is 1. **Light's kappa** (Light 1971,
<https://doi.org/10.1037/h0031643>) averages Cohen's kappa over
the labeler pairs of the same fixed panel, with the pair count
shown beside it; undefined when the panel varies or any pair's
chance agreement is 1, never a mean over the remaining pairs.
The page also shows the **unanimous-task count and share**: on
how many included tasks every answer carried the same label,
undefined when no task qualifies and a real 0 when none is
unanimous, and the **median task agreement** — the middle
per-task agreement of the included tasks beside the observed
mean (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location), undefined when no task qualifies, in the
CSV as `median_task_agreement`. No pass/fail band is applied. A detection batch is refused by
name: kappa is over labels, and box agreement has its own page.
**Per-label agreement.** The batch's **Per-label agreement** page
shows which label drives disagreement, over current answers on
tasks with two or more answers: every pair of answers counts once,
and for each label the pairs split into both-this-label and
mixed (one answer this label, the other different), with
assignments, tasks touched, and the rate both / (both + mixed) —
when a pair
touches the label, how often the other answer agrees with it.
Overall pair agreement sits above the table, beside the
**median label rate**: the middle defined per-label rate (mean
of the two middle rates for an even count), each defined label
weighing equally however many pairs touch it, undefined labels
out and undefined with no defined rate, never 0; it rides on
every CSV row as `median_label_rate`. Beside it, the
**median assignments per label** is the middle assignment
count over every label in the label set (mean of the two
middle counts for an even count), each label weighing equally
including a real zero for an unused label, after
NIST/SEMATECH e-Handbook 1.3.5.1 Measures of Location;
undefined with no labels, never 0, no typical
assignments-per-label count invented, and it rides on every
CSV row as `median_label_assignments`. A CSV download of one row
per label and a printable sheet carry the same
report (signature lines, no form; an archived batch prints
named archived). A label no pair touches is **undefined**,
never 0; a label touched only by mixed pairs has a real rate of
0. Tasks with fewer than two answers and excluded tasks are
counted beside the result, and gold tasks never enter. No
pass/fail band is applied. A detection batch is refused by name:
the breakdown is over labels, and box agreement has its own page.
**Answer revisions.** The batch's **Answer revisions** page shows
every task's answer story in recorded-time order: the original
answer, each revision (the standing one is current, a withdrawn one
is named withdrawn), rework sent and resolved, the adjudication, an
accepted single, final corrections, and any exclusion — each event
with who and when, and the task's final label and provenance beside
it. Counts at the top name tasks, answer versions, median answer
versions per task, revised tasks and their revised share of all
displayed tasks, adjudicated, accepted singles,
final corrections, and excluded. The median is the middle per-task
answer-version count, or the mean of the two middle counts for an
even number of tasks (NIST/SEMATECH e-Handbook 1.3.5.1;
[docs/sources.md](sources.md)); every displayed task counts
once, including an excluded task and an unanswered task at 0. With
no tasks it is undefined, never 0, and no typical revision count
is applied. The revised share is the revised tasks as a percent
of all displayed tasks beside the revised count; with no tasks it
is undefined, never 0, no revised task among tasks is a true
0.00%, and no target share is applied. Gold tasks never enter;
excluded tasks stay in with
their exclusion named, because auditing a task needs the whole
story. Detection answers are shown as box counts. The CSV carries
one row per event in timeline order, with
`median_answer_versions` and `revised_share_percent` on every
row, and a printable sheet
carries the same timeline, median and revised share (signature
lines, no form; an
archived batch prints named archived).

**Batch event log.** The batch screen's Recent events print whole on
a **Printable event log** sheet (newest first, kind counts beside
the total, signature lines, no form; an empty log prints named
empty), and the CSV carries one row per event in the same order.
Beside the kind counts, the batch screen, the printable log and
every CSV row (`median_events_per_kind`) carry the median events
per kind: the middle kind count over the kinds recorded in the
whole log, or the mean of the two middle counts (median
definition: NIST/SEMATECH e-Handbook 1.3.5.1). Kinds with no
event are not invented rows, with no events the median is
undefined, never 0, and no typical events-per-kind count is set.
The **Printable event log across batches**
register (`/all-events/print`, CSV at `/all-events.csv`) lists
every recorded event across batches as recorded, newest first,
so the whole operation's recorded story keeps its paper trace.
Beside the register counts, the printable register and every
CSV row (`median_events_per_actor`) show the median events per
actor: the middle recorded event count per actor named in the
log,
each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); an event with no recorded actor stays outside rather
than being invented as a named actor, an actor with no recorded
event is not invented as a zero, with no named actor at all it
is undefined, never 0, and no typical event count is imposed.
The same register and every CSV
row (`median_events_per_batch`) also show the median events
per batch: the middle recorded event count per batch named in
the
log, each such batch weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); an event recorded with no batch stays outside rather
than being invented as a named batch, a batch with no recorded
event is not invented as a zero, with no named batch at all it
is undefined, never 0, and no typical event count is imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
