### 6a. Review a random sample and read the error rate

This page explains how a random review sample is drawn from finished
tasks and how its error rate is read.

On the batch's **Review sample** page, draw a random sample of the
tasks that have a final (excluded and unfinished tasks are not in
the population). You declare the sample size, the seed (start
number), and the confidence level (90%, 95%, or 99%) — none of
them is preselected, and a size larger than the population is
refused with both numbers named. The draw ranks every task with a
final by SHA-256 of "seed:batch:task id" and takes the first ones
up to your size, so the same seed and size on the same population
always redraw the same tasks, and anyone can reproduce the draw
from the declared seed. Review each sampled task as **correct**
or **error**, with your name and an optional note; a verdict can
be changed or cleared, and a sample can be cancelled with a
reason and restored. The error rate is errors / reviewed, shown
with its counts (e.g. `1/5 = 0.2000`) and a Wilson score interval
at your declared confidence level (Wilson 1927,
https://doi.org/10.1080/01621459.1927.10502953).
No verdicts yet means no error rate is shown — never a silent 0%.
The interval treats the reviewed tasks as a binomial sample; no
finite-population correction is applied, so on a small batch it
reads wider than the batch alone would need. When every task in
the population has been reviewed, the rate is a census and is
shown exact, with no interval. What counts as an error is your
judgment, recorded per task. Each sample exports to CSV with the
declared size, seed, and confidence, the population, reviewed and
error counts, the rate and interval, and one row per sampled task
with its final, verdict, reviewer, and note. Each sample also has a
**Printable audit sheet** page with the same declared size, seed,
and confidence, the same counts, rate, and interval, one row per
sampled task, and signature lines, with no editing controls; a
cancelled sample prints as cancelled with its reason, so the paper
record cannot be read as a live audit. The batch's whole sample
list also prints (**Printable review samples**) and exports to CSV
with the same declared size, seed, and confidence, counts, rate,
and interval per sample; totals count active samples only and a
cancelled sample stays named with its reason outside them. The
screen, the printed list, and every CSV row (`median_error_rate`)
also show the median error rate across active reviewed samples:
each active sample with a reviewed task weighs equally, whatever
its size, and the median is the middle exact errors / reviewed
rate after sorting (the mean of the two middle rates for an even
count; NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location). Unreviewed and cancelled samples stay
outside, and with no active reviewed sample the median is
undefined, never zero. Beside it, the screen, the printed list,
and every CSV row (`median_reviewed_tasks`) show the median
reviewed tasks per active reviewed sample: the middle reviewed
count over the same active reviewed samples, each weighing
equally (the mean of the two middle counts for an even count;
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location). Unreviewed and cancelled samples stay
outside, and with no active reviewed sample this median is
undefined too, never zero; no typical reviewed count is
invented. Every
cancellation and restoration also prints as its own
register (**Printable sample cancellations and
restorations**) and exports to CSV, newest first with who did it
and the cancellation reason as recorded, because restoring a
sample clears that reason from the sample itself. Beside the
register counts, the printable register and every CSV
row (`median_sample_cancellation_decisions_per_actor`) show the
median sample cancellation and restoration decisions per actor:
the middle recorded cancellation/restoration decision count per
actor named in the register, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded
actor stays outside the median, an actor with no recorded
decision is not invented as a zero, with no named actor at all
it is undefined, never 0, and no typical decision count is
imposed. Every draw also prints as its own
register (**Printable sample draws**,
`/batch/<id>/sample-draws/print`, CSV at
`/batch/<id>/sample-draws.csv`), newest first with its declared
size, seed, confidence, and population and who drew it, reading the
same review_sample_drawn events as the batch screen's event log, so
a cancelled sample's draw stays on record. Beside its counts, the
printable register and every CSV
row (`median_sample_draws_per_actor`) show the median sample draws
per actor: the middle recorded draw count per actor named in the
register, each such actor weighted equally (the mean of the two
middle counts for an even actor count; NIST/SEMATECH e-Handbook
of Statistical Methods, 1.3.5.1 Measures of Location). A draw
with no recorded actor stays outside the median rather than
being invented as a named actor, and an actor with no recorded
draw is not invented as a zero; with no named actor at all the
median is undefined, never zero, and no typical draw count is
imposed. The **Printable
review-sample decisions across batches**
register (`/sample-decisions/print`, CSV at
`/sample-decisions.csv`) lists every recorded sample draw,
cancellation, and restoration across
batches as recorded, newest first, so who drew, cancelled, or
restored each sample keeps its paper trace. Beside its counts
it shows the median review-sample decisions per batch: the
middle recorded draw/cancellation/restoration decision count
per batch named in the register, each such batch weighted
equally (the mean of the two middle counts for an even count;
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location), on every CSV row as
`median_sample_decisions_per_batch`. A batch with no recorded
review-sample decision is not invented as a zero, with no
decision at all the median is undefined, never zero, and no
typical decision count is imposed. Beside it, on the printable
register and every register CSV
row (`median_all_sample_decisions_per_actor`), stands the median
review-sample decisions per actor across batches: the middle
recorded draw/cancellation/restoration decision count per named
actor across batches, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded
actor stays outside, an actor with no recorded decision is not
invented as a zero, and with no named actor at all the median
is undefined, never 0. The **Printable cleared
review verdicts**
register (`/batch/<id>/cleared-verdicts/print`, CSV at
`/batch/<id>/cleared-verdicts.csv`) lists every cleared verdict
newest first with who cleared it, reading the same
review_verdict_cleared events as the batch screen's event log.
Beside its counts, the printable register and every CSV
row (`median_cleared_verdicts_per_actor`) show the median cleared
verdicts per actor: the middle recorded cleared verdict count
per actor named in the register, each such actor weighted
equally (the mean of the two middle counts for an even actor
count; NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location). A clear with no recorded actor
stays outside the median rather than being invented as a named
actor, and an actor with no recorded clear is not invented as
a zero; with no named actor at all the median is undefined,
never zero, and no typical clear count is imposed.
The **Printable review verdicts**
register (`/batch/<id>/review-verdicts/print`, CSV at
`/batch/<id>/review-verdicts.csv`) lists every recorded verdict
newest first with who reviewed it, reading the same
review_verdict events as the batch screen's event log, so a
verdict later cleared or overwritten stays on record. The
register and every CSV
row (`median_review_verdicts_per_actor`) show the median recorded
review verdict count per named actor in the batch — the middle
count, or the mean of the two middle counts for an even actor
count, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a verdict with no recorded actor stays
outside, an actor with no recorded verdict is not invented as
a zero, no named actor at all is undefined, never zero, and no
typical verdict count is imposed.

Sources: the verified measure references are collected in
[sources.md](sources.md).
