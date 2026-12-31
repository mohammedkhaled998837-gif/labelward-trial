### 8. The month: several batches, people joining and leaving

This page explains the month view: several batches in one period, with
people joining and leaving.

On the **Month** page, choose the period — no period is assumed. A
batch belongs to the period by its creation date (the lead's rule,
printed on the report). The month view and its downloadable
report (Markdown and JSON) list every batch in the period
and then totals that are the plain sum of those rows:
imported = delivered + ready + excluded
+ unlabeled (delivered counts only tasks inside the current
 delivery version; ready is final but not yet delivered, and a
 task sent back for rework has no final until it returns), finals by provenance and label, delivery versions recorded, and
send-backs sent/reworked/still open for those batches. Beside the
finals total, the median finals per batch is the middle batch final
count in the period (the mean of the two middle counts for an even
batch count), each batch weighted equally including one holding no
finals, after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location; a period with no batch shows it
undefined, never 0, no typical batch size is set, and
`median_batch_finals` rides on every month CSV row and in the JSON
report. Beside it, the median unlabeled per batch is the middle
batch unlabeled count in the period (the mean of the two middle
counts for an even batch count), each batch weighted equally
including one holding none, after the same 1.3.5.1; a period with
no batch shows it undefined, never 0, no typical unlabeled count
is set, and `median_batch_unlabeled` rides on every month CSV
row, every month-batches CSV row, and in the JSON report.
On the printable month batches sheet, the median excluded per
batch is the middle batch excluded count in the period (the
mean of the two middle counts for an even batch count), each
batch weighted equally including one holding none, after the
same 1.3.5.1; a period with no batch shows it undefined,
never 0, no typical excluded count is set, and
`median_month_excluded_per_batch` rides on every
month-batches CSV row as the last column.
Beside the labeler rows, the median submitted per labeler
is the middle submitted count among the period's labeler rows (the
mean of the two middle counts for an even labeler count), each
labeler weighted equally including one who submitted none, after
the same section; a period with no labeler row shows it undefined,
never 0, no typical submitted count is set, and
`median_submitted_per_labeler` rides on every month CSV row, every
month-labelers CSV row, and in the JSON report. (Issued
periods below attribute send-backs to their event month instead,
carrying still-open across months; the two reports answer
different questions and neither borrows the other's totals.)
Agreement is shown per batch,
original and current, and pooled across the period only when the
classification batches share one label set — kappa per pair, alpha
over all labelers (sources in §Formats below); detection batches and
differing label sets are counted and named, never silently pooled.

People change during a month. A new labeler is added on the
**Labelers** page and can be assigned from then on. When someone
leaves, record it there with a reason and who recorded it: their
name, answers, and finals stay in every report, and they receive no
new assignments — assigning or reassigning work to them is refused,
naming the leaving record with its recorded left date (the date the
lead entered, not the entry timestamp). **Reactivate** is the undo for a mistaken
record (or a return), also with a recorded reason. The month report
shows each labeler's batches, assignments, submitted, match against
final (original and current), cancelled, and send-backs, with their
standing — active, or left with date and reason. The same month, for
the period you chose, prints as a clean sheet (Printable month
sheet beside the report downloads) with the same totals, batch
rows, and labeler rows; without a chosen period it is refused by
name, because no period is assumed. The same chosen period also
downloads as CSV (Download month CSV beside the sheet link) with
the total, batch, and labeler rows and the period dates on every
row, formula cells escaped. The month's corrections to delivered
finals print as their own sheet (Printable month corrections beside
the section) and CSV, with the then -> now delta per final label
and withdrawn corrections named, from the same month figures.
Beside its counts the sheet and every CSV
row (`median_month_corrections_per_actor`) carry the median
recorded corrections per named actor in the chosen period:
the middle
correction count over named actors (mean of the two middle counts
for an even count), each such actor weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location. Current and withdrawn corrections both count; an
actor with no correction in the period is not invented as a zero,
with no named actor it is undefined, never 0, and no typical
correction count is set for you. The month's project split prints
as its own sheet (Printable month projects beside the Projects
section) and CSV, with Unassigned and
Total rows, from the same month figures. Beside its counts the
sheet and every CSV row (`median_month_imported_per_project`)
carry the median imported task count per named project in the
chosen period: the middle imported count over named
projects (mean of the two middle counts for an even count),
each such project weighted equally, after the NIST/SEMATECH
e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. The
Unassigned and Total rows stay outside the median; a named
project with no batch in the period is not invented as a zero,
with no named project it is undefined, never 0, and no typical
imported count is set for you. The month's labeler rows
print as their own sheet (Printable month labelers beside the
Labelers section) and CSV, with standing and match-final original
and current, from the same month figures. Beside the labeler
count, the printable sheet and every CSV
row (`median_month_assignments_per_labeler`) show the median
month assignments per labeler: the middle assignment count
per labeler named in the period rows, each such labeler
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A
labeler with no row in the period is not invented as a
zero, with no labeler row at all it
is undefined, never 0, and no typical assignment count is
imposed. The month's batch rows
print as their own sheet (Printable month batches beside the batch
table) and CSV, from the same month figures. The month's pooled
agreement prints as its own sheet (Printable month pooled agreement
beside the pooled section) and CSV, with original and current
answers and every labeler pair, from the same month figures. The
median compared tasks per pair beside the pair count on that
sheet, and in every CSV row as
`median_month_pooled_compared_per_pair` carrying that row's
answer-set median, is the middle pair compared count in each
answer set (mean of the two middle counts for an even pair
count), each pair weighted equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
A pair with no compared task is not invented as a zero; with no
pair in an answer set it is undefined, never 0, and no typical
compared count is set for you.

Sources: the verified measure references are collected in
[sources.md](sources.md).
