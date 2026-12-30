### 4. Adjudicate, with a written reason

This page explains how disagreements are decided with a written reason so a batch can be delivered.

The batch's **Adjudication triage** page counts the current
disagreements blocking delivery — answers that disagree, with no
adjudication and no exclusion; agreed, adjudicated, single, awaiting,
rework-open, and excluded tasks are not in the queue. You choose the
order: oldest disagreement first (the earliest time the current
disagreement became known, i.e. the latest active answer on the
task), by label pair, or by labeler pair, each comparing the sorted
pair, with ties broken by task id so the same choice always gives
the same list. There is no default priority and no sourced ranking:
nothing is ordered or exported before you choose, an unknown order
word is refused by name, and the CSV download carries the same order
with the criterion and blocking count on every row. Beside the
blocking count stands its share of every task in the
batch (blocking disagreements over all tasks, two decimals,
undefined when the batch has no tasks; no target share is
applied), and
beside it the median active answers per blocking task (the middle
answer count, mean of the two middle counts for an even number of
blocking tasks, each blocking task weighted equally, undefined
with no blocking task; NIST/SEMATECH e-Handbook 1.3.5.1; no
typical answer count is applied), on the screen, the printable
sheet, and as `task_count`, `blocking_percent`, and
`median_answers` on every CSV row. Adjudicating a
task removes it from the queue and drops the blocking count. The
**Printable adjudication triage sheet** shows the same queue as a
clean page for paper or PDF, with the same blocking count and order
and no form; it refuses without a chosen order, like the CSV.

**Disagreement aging.** The batch's **Disagreement aging** page
shows how long each blocking disagreement has waited
unadjudicated, oldest first: a disagreement is known from the
latest current answer that made the answers differ, and its age
is whole days from that date to an as-of date **you** enter.
There is no default as-of and no sourced deadline band, so no
age is called late; the screen asks first, the CSV export
refuses without an as-of, and the CSV carries the as-of on
every row. A disagreement dated after your as-of is
future-dated and named, never clamped to zero. Oldest, median,
mean, first- and third-quartile, interquartile-range, and median
absolute deviation (MAD) age are shown; MAD is the median of
|age - median age| over the same signed ages (Rousseeuw & Croux
1993, Alternatives to the Median Absolute Deviation, Journal of
the American Statistical Association 88(424), 1273-1283), undefined
with nothing blocking and a real 0 for one age; quartiles use the inclusive linear-interpolation
definition (Hyndman & Fan 1996, type 7,
https://doi.org/10.1080/00031305.1996.10473566), sorted position
1 + (n - 1) * p for p = 0.25 / 0.75, with IQR = Q3 - Q1 over
the same signed ages as the median and mean. With nothing
blocking they are undefined, never 0; one age has Q1 = Q3 = that
age and a real IQR of 0. Beside them the age range is the oldest signed age minus the
youngest signed age, undefined with nothing blocking and a real
0 for one age. Both aging CSVs carry
`age_q1_days`, `age_q3_days`, `age_iqr_days`, `age_mad_days`, and
`age_range_days` on every row. You may also enter your own maximum wait in
whole days — nothing is preselected and no deadline is invented
for you — and only then is each row named within or over that
maximum, with its days over, the within/over counts, and the
share within; future-dated rows stay out of that share, and with
no maximum entered (or nothing judged) the share is undefined.
An invalid maximum is refused by name and nothing is aged or
exported; the CSV carries the maximum, verdict, and share on
every row. The **Printable adjudication queue** sheet shows the
same aged queue on a clean page for paper or PDF, with the
as-of, your maximum (or named as none entered), and signature
lines; like the CSV it refuses without an as-of. The
**Printable adjudication aging across batches** sheet and its
CSV read the same aged rows from every batch at the as-of and
maximum you enter, oldest first on one sheet, and likewise
refuse without an as-of. Beside the blocking count it shows
the median blocking disagreements per batch named in the
register (`median_all_blocking_per_batch` on every CSV row):
the middle blocking count per such batch, each weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no
blocking disagreement is not invented as a zero, with nothing
blocking it is undefined, and no typical blocking count is
imposed.

**Duplicate tasks.** The batch's **Duplicate tasks** page lists pairs
of tasks whose text similarity — the Jaccard index over normalized
word sets (words in both / words in either; case and punctuation
ignored, so exact copies score 1) — is at least a threshold **you**
type in. There is no default and no sourced value, so the screen
asks first and the CSV export refuses without one; a threshold
outside (above 0, at most 1] is refused by name. Tasks with no
words (image-only or punctuation-only) are named as not compared
and never form a pair, and gold tasks never enter. Beside the pair
count, the
screen and printed sheet show the median similarity of the listed
pairs — the middle similarity, or the mean of the two middle
similarities for an even pair count (NIST/SEMATECH e-Handbook of
Statistical Methods 1.3.5.1, Measures of Location) — undefined when
no pair is listed, never 0. The CSV carries one row per pair with
the threshold, similarity, median similarity, and shared/union word
counts.
The same pairs print as a clean sheet for paper or PDF, with the
threshold you chose, the not-compared tasks named, and signature
lines; like the CSV it refuses without a threshold.

Sources: the verified references are collected in
[sources.md](sources.md).
