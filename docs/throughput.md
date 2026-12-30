# Throughput, lead time, prediction, drift, error trend

This page explains labeler throughput, lead time, prediction, drift, and the error trend.

**Labeler throughput.** The batch's **Labeler throughput** page
shows how fast each labeler's current answers were recorded, from
the `lead_time` seconds the Label Studio import carried: answered,
timed, and untimed counts, total, mean, median, Tukey trimean,
median absolute deviation, first and third quartiles,
interquartile range, fastest and slowest recorded seconds, and
their range (slowest - fastest; NIST/SEMATECH e-Handbook 1.3.5.6;
[docs/sources.md](sources.md)) of recorded seconds, and tasks
per hour (timed answers x 3600 / total recorded seconds). Quartiles
use inclusive linear interpolation at sorted position
`1 + (n - 1) * p` (Hyndman and Fan 1996, type 7;
[docs/sources.md](sources.md)), and the interquartile range is
Q3 - Q1. The trimean is (Q1 + 2*median + Q3) / 4 (Tukey 1977;
[docs/sources.md](sources.md)). The median absolute deviation is the unscaled
median(|recorded - median|) in seconds (Hampel 1974;
[docs/sources.md](sources.md)); no scaling factor and no
fast/slow band is applied. An answer's results repeat its lead_time, so it counts
once per answer. Answers with no recorded time are counted beside,
never guessed; no recorded times, or a zero total, is
**undefined**, never 0 or infinite. Excluded and gold tasks never
enter. The CSV carries one row per labeler with the same counts and
rates, and the printable throughput sheet carries the same report
on paper with prepared/reviewed signature lines.
**Lead-time outliers.** The batch's **Lead-time outliers** page
lists current answers whose recorded `lead_time` is far from the
batch's median recorded time, so stuck or rushed work is visible
before delivery. You enter the factor (above 1): slow is strictly
over factor x median, fast is strictly under median / factor, and
exactly at either bound is not an outlier. There is no default
factor and no sourced value, so nothing is listed or exported
before you choose. Answers with no recorded time are counted
beside, never guessed; no timed answers leaves the median
**undefined**, and a zero median lists no rows, so a ratio is
never infinite. Excluded and gold tasks never enter. The CSV
carries the factor and median on every row, the factor exactly
as you entered it, never rounded to a different bound, and the
printable lead-time outliers sheet carries the same report on
paper with prepared/reviewed signature lines.
**Prediction uncertainty queue.** Model predictions in a Label
Studio import file are stored apart from labeler work — they never
enter agreement, finals, or delivery — with their recorded
confidence (`score`), predicted label, and model version. The
batch's **Prediction uncertainty queue** page lists the tasks
whose confidence is strictly below a threshold **you** enter
(above 0, at most 1), least confident first, so the model's most
uncertain tasks reach humans first; per task the lowest scored
prediction decides. There is no default threshold and no sourced
value, so nothing is listed or exported before you choose. A
prediction with no recorded score is counted as no-score and
never queued on a guessed confidence, and a score outside [0, 1]
in the file rejects that record by name. Beside the counts stands
the median scored confidence — the middle deciding confidence
over scored tasks, the mean of the two middle values for an even
count (NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1,
Measures of Location) — undefined when no task is scored, and no
confidence band is applied. The CSV carries the threshold and
`median_confidence` on every row. The **Printable prediction uncertainty
queue** sheet prints the same queue at the threshold you entered
(signature lines, no form); without a threshold it is refused by
name like the CSV.
**Label drift.** The batch's **Label drift** page compares this
batch's final label distribution (final boxes by label for a
detection batch, named as such) with another batch **you** choose:
per label, the final count and share in each batch and the share
change in percentage points (other minus this), plus the total
variation distance — half the sum of the absolute share changes —
and the Jensen-Shannon divergence in bits (log base 2, range
0 to 1; Lin, J. (1991), Divergence measures based on the Shannon
entropy, https://doi.org/10.1109/18.61115) and the Hellinger
distance (range 0 to 1, sqrt(1 - sum sqrt(p_i * q_i)) over the
two share distributions; Hellinger, E. (1909),
https://doi.org/10.1515/crll.1909.136.210) and the Bhattacharyya
coefficient (range 0 to 1, sum sqrt(p_i * q_i), the overlap the
Hellinger distance is sqrt(1 - BC) of; Bhattacharyya, A. (1943),
Bulletin of the Calcutta Mathematical Society 35, 99-109) and the
cosine similarity of the two share distributions (range 0 to 1,
sum(p_i * q_i) / sqrt(sum p_i^2 * sum q_i^2); Salton, G. &
McGill, M. J. (1983), Introduction to Modern Information
Retrieval, McGraw-Hill), which stay finite when a label is
absent from one batch, and the directed Kullback-Leibler
divergence D(this batch || other batch) in bits,
sum p_i log2(p_i / q_i) over labels present in this batch
(Kullback, S. & Leibler, R. A. (1951), On information and
sufficiency, https://doi.org/10.1214/aoms/1177729694), so
swapping the batches changes the value, and the Canberra
distance over the shares, sum |p_i - q_i| / (p_i + q_i)
(Lance, G. N. & Williams, W. T. (1967), Mixed-data
classificatory programs. I. Agglomerative systems, Australian
Computer Journal 1(1), 15-20), so each label's share change is
weighed against how common the label is in the two batches
together and a label present in only one batch contributes 1.
Identical direction
gives cosine similarity 1 and disjoint labels give 0, and
identical distributions give Kullback-Leibler divergence 0 and
Canberra distance 0, and disjoint labels give Canberra distance
one per label present; a
label present in this batch but absent from the other leaves
the divergence undefined, never an invented infinity or a
smoothed value, and a batch with no finals leaves both
undefined, never zero. Beside it the symmetric Jeffreys
divergence in bits, sum (p_i - q_i) log2(p_i / q_i),
equivalently D(this batch || other batch) +
D(other batch || this batch) (Jeffreys, H. (1946), An invariant
form for the prior probability in estimation problems,
Proceedings of the Royal Society A 186, 453-461), so swapping
the batches does not change it: identical distributions give
0, a label present in either batch but absent from the other
leaves it undefined, never an invented infinity or a smoothed
value, and a batch with no finals leaves it undefined, never
zero. Beside them the Morisita-Horn
similarity of the two share distributions (range 0 to 1,
2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2); Morisita, M.
(1959), Measuring of interspecific association and similarity
between communities, Memoirs of the Faculty of Science, Kyushu
University, Series E (Biology) 3, 65-80; Horn, H. S. (1966),
Measurement of "overlap" in comparative ecological studies,
American Naturalist 100(914), 419-424): identical
distributions give 1, disjoint labels give 0, and a batch
with no finals leaves it undefined, never zero. Beside them
the Bray-Curtis dissimilarity over the counts (range 0 to 1,
sum |a_i - b_i| / (total A + total B); Bray, J. R. & Curtis,
J. T. (1957), An ordination of the upland forest communities
of southern Wisconsin, Ecological Monographs 27(4), 325-349,
https://doi.org/10.2307/1942268): unlike the share measures,
a difference in batch size counts too, so identical counts
give 0, identical shares at different totals give a positive
value, disjoint labels give 1, and a batch with no finals
leaves it undefined, never zero. Beside them the
symmetric chi-square distance over the shares,
sum (p_i - q_i)^2 / (p_i + q_i), range 0 to 2 (Nielsen, F. &
Nock, R. (2013), On the chi square and higher-order chi
distances for approximating f-divergences, IEEE Signal
Processing Letters 21(1), 10-13,
https://doi.org/10.1109/LSP.2013.2288355): identical
distributions give 0, disjoint labels give 2, and a batch with
no finals leaves it undefined, never zero. Beside them the
Ruzicka similarity over the shares,
sum min(p_i, q_i) / sum max(p_i, q_i), range 0 to 1 (Ruzicka, M.
(1958), Anwendung mathematisch-statisticher Methoden in der
Geobotanik (synthetische Bearbeitung von Aufnahmen), Biologia,
Bratislava 13, 647-661): identical distributions give 1,
disjoint labels give 0, and a batch with no finals leaves it
undefined, never zero. Beside them the median absolute share
change in percentage points: the middle absolute share change
over the labels present in either batch (the mean of the two
middle values for an even count), after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location; identical distributions give 0, and a batch with no
finals leaves it undefined, never zero.
There is no default pairing and no sourced drift threshold, so
nothing is compared or exported before you choose and no verdict
is computed; choosing this batch itself, an unknown batch, or a
different basis (final labels against final boxes) is refused by
name. A label present in only one batch stays visible with a zero
count on the other side, and a batch with no finals yet leaves its
shares, the distances, and the divergence undefined, never zero.
The CSV download carries both batches, totals, counts, shares,
deltas, the distances, and the divergence per label.
The **Printable label drift** sheet prints the same comparison
against the other batch you entered (signature lines, no form);
without a chosen other batch it is refused by name like the CSV.

**Error-cause trend.** The batch's **Error-cause trend** page counts
recorded error causes by ISO week, so you can see whether a cause is
rising or falling. An error is an original answer that differs from
the final label; its cause is the one you recorded for that labeler's
pattern on the Repeated errors page, and an error with no recorded
cause counts as **uncategorised**, named, never dropped. Each error
is dated by its adjudication — the ISO week (Monday start,
`YYYY-Www`) of the day the adjudication was recorded — and errors
with no adjudication date are counted beside the weeks, never
guessed into one. Excluded and gold tasks never enter. A detection
batch is refused by name: causes are recorded over labels. Beside
the weeks, causes are Pareto-ranked over the dated errors, largest
first (ties by name), each with its share percent and the
cumulative percent (Pareto chart, Juran & De Feo, *Juran's Quality
Handbook*); the cumulative comes from exact counts, so the last
cause reaches 100.00, and no 80/20 cutoff or vital-few verdict is
applied. Beside the ranking, the concentration of the dated
errors over causes is shown as the Herfindahl-Hirschman index
(the sum of the squared cause shares as fractions, 0 to 1;
Herfindahl 1950, Hirschman 1945,
https://www.justice.gov/atr/herfindahl-hirschman-index); one
cause only is a real 1.0000, no dated errors is undefined, and
no concentrated/not-concentrated band is applied. Each week
cell is the count and that cause's share
percent of the week's dated errors, so a cause taking over a
week is visible even when its share over all dated errors is
unchanged; a cause absent that week is a real 0 (0.00%). Beside
the weekly totals, the median weekly dated errors is the middle
listed-week total (the mean of the two middle totals for an
even count of listed weeks; NIST/SEMATECH e-Handbook 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
Only weeks with dated errors are listed, so an unlisted
calendar week is not counted as a zero week, and not-dated
errors stay out; with no listed week the median is undefined,
never 0, and no weekly-error target is applied. The
CSV carries one row per week and cause with the week
total and that cause's total, share, cumulative percent,
share percent of that week, the cause concentration, and the
median weekly dated errors on every row, and
the printable sheet beside it carries the same weeks, causes,
totals, and ranking for paper or PDF, with prepared/reviewed
signature lines.

Sources: the verified references are collected in
[sources.md](sources.md).
