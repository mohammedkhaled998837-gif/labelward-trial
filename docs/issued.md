### 11. Issued months, quarters, and years

This page explains issued months, quarters, and years, and the fiscal calendar you declare.

Owner: the QA lead; no external source sets your fiscal calendar,
so the program invents none. On the **Periods** page, the chosen
period also shows its **median finals per label** beside the
final-label counts: the middle final count over the period's
labels, each label weighted equally including a real zero (the
mean of the two middle counts for an even label count), after
NIST/SEMATECH e-Handbook 1.3.5.1 Measures of Location. A period
with no label counts shows it undefined, never 0, and no typical
finals-per-label count is invented; the printable periods sheet
prints the same median, and the periods CSV carries it on the
period row (`median_period_finals_per_label`, empty when
undefined). To issue, first name
the fiscal-year start month — nothing is preselected. Quarters are
the 3-month blocks from that month. The recorded setting also
prints as a clean sheet with a CSV beside it, same row as saved:
current month, who set it, when, and the change reason, with not
set named and no calendar assumed. **Issue** freezes a month
report (Markdown + JSON, SHA-256 recorded, issuer and issue date
named, note written or explicitly confirmed absent) as a version;
re-issuing makes the next version beside it with a written reason,
and withdrawing a version needs a reason and keeps its files
downloadable, marked withdrawn. The issuer, note, and re-issue
reason, the withdrawal reason and who withdraws it, and who sets the
fiscal-year start and its change reason are read as typed: a control
character other than tab (line breaks allowed in the note and
reasons) is refused naming the field and its code, and nothing is
issued or changed. The period itself is read as typed too: the
level must be month, quarter, or year, the first month a plain
YYYY-MM, the fiscal start a plain month number, and the month
report's start and end plain YYYY-MM-DD dates — a spelling such as
`2_27-04` or a control character around the value is refused by
name (with its U+XXXX code) and nothing is reported, issued, or
changed, while Arabic-Indic digits and space/tab padding pass. A
blank level typed in the address (`level=`) is refused by name the
same way; it never silently becomes the month. A parameter name a page does not read (a typo such as `levl=month`) is refused by name the same way, with a blank name named blank and a control character in a name named by its code, and nothing is shown rather than the default period or list nobody asked for, while the parameters each page reads behave as before. A quarter issues only from its 3
issued months and a year only from its 4 issued quarters: a
missing month or quarter is refused by name, nothing is issued,
and nothing is estimated. No period — month included — issues
before the fiscal start is named, an issue date before the period
starts is refused, and one more than 366 days after it ends is
printed as a warning on the report face; issuing before the
period ends carries the same face warning, recorded as entered. Quarter and year
"then" totals are exactly the sum of the issued child versions
named on the report, even when issued after a correction or a
send-back reworked in a later quarter: current data is shown
beside them as named then/now/delta lines, never mixed in and
never a silent restatement. Only structural drift refuses —
a batch belonging to a child period that was never in its
issued child (a late batch) is named until that child is
re-issued, so issued totals never sit beside agreement over
other batches. Send-backs belong to their event month (sent,
reworked, recalled by the recorded date entered on the screen,
blank = today and said beside the field); still-open is the
count open at period end, carried across months. Deliveries
count delivery versions, not files: a corrected delivery adds
one version. Excluded tasks and detection box-set finals never
enter classification final or label counts. Issuing is atomic: concurrent attempts mint one
version, the rest are refused by name, and an identical
re-issue (same issuer, date, note and reason) is refused so
a double submission cannot mint versions. A frozen report
whose files no
longer match its recorded SHA-256 is not served; the Periods
list names the hash mismatch. Quarter and year totals are the sum of
the issued child versions named on the report; agreement is
recomputed from the underlying answers, never averaged from
period rates (kappa/alpha sources in §Formats). Correcting an old
final after issuing never rewrites an issued report: the Periods
page shows **then / now / delta** with each difference a caused
line, and the issued files stay byte-identical. The chosen period
also prints as a clean sheet with the same state, now totals,
then/now/delta lines, and issued-reports list, and downloads as
CSV with the same rows; no level or first month chosen is refused
by name, never assumed. One issued version also prints as a clean
sheet and downloads as CSV from its frozen totals, withdrawn
versions named with who and why, and a hash mismatch refused by
name like its files. The **Printable issued reports** register
prints every issued version in the same order as the Periods
screen, withdrawn named with who and why, with the same register
as CSV. Beside the register, the Periods screen, the printable
register and every CSV row (`median_versions_per_issued_period`)
show the median versions per issued period: the middle version
count per issued period, withdrawn versions included, each
issued period weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); with no issued period it is undefined, never 0, and
no typical version count is imposed. Beside the issued and
withdrawn counts, the Periods screen, the register, and every
CSV row (`standing_share_percent`) show the standing share:
versions with status issued over all versions, withdrawn
versions staying in the denominator, two decimals half-up; no
versions means the share is undefined, never 0, every version
withdrawn is a true 0.00%, and no target share is set. Changing the
fiscal start needs a reason and is refused when it would move an
already-issued month into a different fiscal year. The
worked example (fiscal year from April, year imported
164 = delivered 161 + excluded 3) is
[fixtures/annual/README.md](../fixtures/annual/README.md).

Sources: the verified references are collected in
[sources.md](sources.md).
