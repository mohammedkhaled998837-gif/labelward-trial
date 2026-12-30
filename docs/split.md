### 6c. Split the finals into train, validation, and test

This page explains how final results are split into train, validation,
and test sets at the shares you declare.

On the batch's **Dataset split** page, declare the train,
validation, and test shares (percents adding up to 100), a seed,
and whether the split is stratified by final label. The program
assumes none of these: there is no standard share or seed to
default to, so they are yours to declare. The population is tasks
with a final result that are not excluded; unfinished and excluded
tasks are counted on the page and never split, and gold tasks never
enter. Counts use the largest-remainder method (each split gets
floor(population x share / 100), leftover tasks go to the largest
fractional remainders, ties in train, validation, test order), so
counts always sum to the population. Stratified, the same
allocation runs inside each final label, so stratified totals may
differ slightly from the declared shares. Which tasks land where
follows SHA-256 of `seed:batch:task id` ascending, so the same
declared inputs on the same finals reproduce the same split. The
split exports to CSV, one row per final task with its final label
and split and the declared shares, seed, and stratification on
every row. Beside each count, the screen, the printable sheet, and
the CSV show the actual share of the split and its signed
difference from the declared share in percentage points
(`actual_train_percent` and `train_difference_points`, and the
same for validation and test), so a stratified total that lands
off the declared share says by how much; on an empty population
the actual shares are undefined, never zero, and no tolerance
band is assumed. Beside them stands the median absolute
difference from declared: the middle of the three splits'
absolute actual-minus-declared differences in percentage points
(NIST/SEMATECH e-Handbook 1.3.5.1), on the screen, the printable
sheet, and every CSV row as
`median_absolute_difference_points`; an empty population's
median is undefined, never zero. Beside the counts, the screen, the printable
sheet, and every CSV row (`median_final_tasks_per_label`) show
the **median final tasks per label**: the middle per-label final
count over the labels present in the split population, each label
weighted equally (the mean of the two middle counts for an even
number of labels), after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. With no final
tasks split the median is undefined, never 0, and no typical
per-label count is assumed. The printable dataset split
sheet beside the CSV prints the same split with the declared
shares, seed, and stratification, per-label counts, and
signature lines and no
editing controls; printing without declared shares, a seed, or a
stratification choice refuses by name like the CSV, an archived
batch prints named archived, and shares of an empty population
are undefined, never zero.

Sources: the verified measure references are collected in
[sources.md](sources.md).
