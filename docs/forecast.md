### 6b. Forecast when the batch finishes

This page explains how the batch completion date is forecast from the
start date and daily rates you declare.

On the batch's **Completion forecast** page, enter a start date and
a daily rate (tasks per day) for every labeler with
remaining work (pending plus rework assignments; gold and
excluded tasks are not remaining work). The program assumes
no rate and no start date: a labeler with remaining work and
no declared positive rate refuses
the forecast by name. Days are calendar days --
ceil(remaining / rate) per labeler, finish = start + days - 1, and
the batch finish is the latest labeler finish, and the forecast
names the labeler(s) who determine it (everyone tied at the
latest finish) on the screen, the printable sheet, and the CSV.
Beside it, the median labeler days is the middle forecast-days
value (the mean of the two middle values for an even count), with
every labeler weighted equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location;
it is undefined when no assigned work remains, and no target
days value is set. Beside the total remaining, the median
remaining per labeler is the middle remaining-task count over
the labelers with remaining work (the mean of the two middle
counts for an even count), with every such labeler weighted
equally, after the same source; a labeler with nothing left
stays out rather than counting as zero, it is undefined when no
assigned work remains, and no typical remaining count is set.
Both medians appear on the screen, the printable sheet, and the
CSV. Weekends and holidays are yours to allow for
in the rates you declare.
Unassigned tasks and open disagreements awaiting adjudication are
named on the page as not covered by labeler rates. The forecast
exports to CSV with the declared start date and rates, one row per
labeler, and the batch finish. A **Printable completion forecast
sheet** page shows the same declared start date, rates, remaining
counts, and finish dates with signature lines and no editing
controls; printing without a declared start date or rate refuses
by name like the CSV, an archived batch prints named archived,
and no finish date is invented when no assigned work remains.
The **Printable remaining work across batches**
register (`/remaining-work/print`, CSV at
`/remaining-work.csv`) lists the same pending, rework, and
remaining counts for every batch and
labeler with work left, plus each batch's unassigned tasks and
open disagreements, assuming no daily rate and no start date.
Beside its counts, and beside the register links on the Completion
forecast screen, the median remaining per batch is the middle
assigned pending + rework count per batch across all
batches (the mean of the two middle counts for an even
batch count), each batch weighted equally and counted
once, after
NIST/SEMATECH e-Handbook 1.3.5.1; unassigned tasks and open
disagreements stay separate, a batch with no assigned remaining
work counts as a real zero, with no batch it is undefined, and
no typical remaining count is set. `median_remaining_per_batch`
rides on every register CSV row. Beside it, the median
remaining across batches per labeler is the middle total
assigned pending + rework count per labeler with remaining
work in any batch (the mean of the two middle totals for an
even labeler count), each such labeler weighted equally,
after NIST/SEMATECH e-Handbook 1.3.5.1; a labeler with no
remaining work anywhere is not invented as a zero, with no
such labeler it is undefined, and no typical remaining count
is set. `median_all_remaining_per_labeler` rides on every
register CSV row.

Sources: the verified measure references are collected in
[sources.md](sources.md).
