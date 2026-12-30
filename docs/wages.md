### 13. Hours and pay, and the accountant statement

This page explains hours, pay statements, and the accountant statement for a period you declare.

Open **Hours and pay** and create a pay statement for the period you
declare: period start and end, the currency name as you pay it, and
how many decimal places pay is rounded to. None of these has a
source that could choose for you, so none is preselected — a blank
currency, blank places, or an end before the start is refused by
name and nothing is saved. Then add each labeler's hours and hourly
rate as you recorded them; a blank rate or zero/negative hours is
refused by name, an explicit rate of 0 is your stated choice and
pays 0, and a second active entry for the same labeler in one
statement is refused naming them, so nobody is paid twice by
accident. Money is Decimal end to end, never float: pay per line
is hours x rate rounded half-up to the declared places, and the
statement total is the sum of the rounded lines, so the lines add
to the total exactly. Correct an entry's hours or rate with a
reason (old and new stay in history), or cancel and restore an
entry or the whole statement with a reason, all from the screen.
**Printable wage corrections** and its CSV carry that same
correction history for one statement — old and new hours, rate
and pay at the statement's declared rounding, the exact change,
reason and who corrected it, cancelled entries named — as a clean
sheet with prepared-by / reviewed-by signature lines. Beside
the register counts, the printable register and every CSV row
(`median_wage_corrections_per_entry`) show the median
corrections per corrected entry in that statement: the middle
correction count per corrected entry named in the register,
or the mean of the two middle counts for an even entry count,
each such entry weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); an entry nobody corrected is not invented as a
zero, with no correction at all it is undefined, never zero,
and no typical correction count is imposed. **Printable wage statement decisions**
(`/wages/decisions/print`, CSV at `/wages/decisions.csv`) reads the
same created/cancelled/restored events the Hours and pay screen
records, newest first, so a cancelled-then-restored statement
keeps its decisions on paper even though restoring clears the
cancelled fields on the list. Beside the register counts, the
printable register and every CSV row
(`median_wage_statement_decisions_per_actor`) show the median
wage statement decisions per actor: the middle recorded wage
statement created/cancelled/restored decision count per actor
named in the register, each such actor weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
recorded actor stays outside the median, an actor with no
recorded decision is not invented as a zero, with no named
actor at all it is undefined, never 0, and no typical
decision count is imposed. **Printable wage entry decisions**
(`/wages/entry-decisions/print`, CSV at
`/wages/entry-decisions.csv`) reads the same
added/corrected/cancelled/restored entry events across every
statement, newest first, so a cancelled-then-restored entry keeps
its decisions on paper even though restoring clears the cancelled
fields on the statement. Beside the register counts, the
printable register and every CSV row
(`median_wage_entry_decisions_per_actor`) show the median wage
entry decisions per actor: the middle recorded wage entry
added/corrected/cancelled/restored decision count per actor
named in the register, each such actor weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no recorded
actor stays outside the median, an actor with no recorded
decision is not invented as a zero, with no named actor at all
it is undefined, never 0, and no typical decision count is
imposed.
**Accountant statement (CSV)** exports the period, currency,
decimal places, one row per active entry (labeler, hours, hourly
rate, currency, pay), and the total; cancelled entries are left
out, counted in a closing row, and each named with its reason in
its own closing row, registered labelers with no
entry in the statement are named in closing rows so the total
excludes nobody silently, and a cancelled statement refuses
export until restored. **Printable statement** is the same
statement as a clean page for paper or PDF: period, currency,
decimal places, who created it, one row per active entry, the
total the lines add to, cancelled entries excluded, counted, and
each named with its reason, registered labelers with no entry
named as not in the total,
and blank prepared-by / received-by signature lines — no editing
forms or navigation, and the screen-only links back and to the
CSV do not print. It reads the same totals as the screen and the
CSV, and a cancelled statement refuses printing until restored,
so it cannot be printed as payable. Beside the total, the
statement screen, the printable statement and every accountant
CSV entry and total row (`median_hourly_rate`) show the
**median hourly rate** of the active entries: the middle
recorded rate, each active entry weighing equally (mean of the
two middle rates for an even count, exact Decimal;
NIST/SEMATECH e-Handbook 1.3.5.1); cancelled entries stay
outside, a labeler with no entry is not invented, and no active
entry is **undefined** (blank in CSV), never 0. No typical rate
is applied. **Printable pay statements**
on the Hours and pay screen is the whole list as a clean sheet
with the same rows as the screen and its **Download CSV**: every
statement with period, currency, total hours, total pay and
standing, cancelled statements named with their reason and left
outside the active totals, which are summed per currency as
declared with no invented exchange rate, plus prepared-by /
reviewed-by signature lines. Beside those totals, on the screen,
the printable list and the CSV (`median_statement_pay` on every
row), stands the **median statement pay** per currency: the
middle active statement total in that currency (the mean of the
two middle values for an even count, exact Decimal), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. A currency with no active statement has
no median — undefined, never 0 — and no typical-pay target is
invented. Beside it stands the **median statement hours** per
currency (`median_statement_hours` on every CSV row): the
middle active statement hours in that currency, on the same
definition, with cancelled statements outside and no
typical-hours target invented.

**Cost per final task** (from a batch's agreement page) divides
the total pay of the wage statements **you select** by that
batch's final tasks (classification finals plus decided detection
box sets; gold and excluded tasks never count). There is no
default selection, because no source can know which pay period
belongs to which batch, so nothing is computed or exported before
you select. Money stays Decimal: the cost is rounded half-up to
4 places with the exact selected total and final count beside it,
and a batch with no finals shows **undefined**, never 0. A
cancelled statement is refused until restored, and statements in
different currencies are refused by name rather than added at an
invented rate. Each selected statement also shows its share of
the selected pay (half-up to 2 places; a zero selected total is
undefined, never an invented 0% or 100%). The CSV carries one row
per selected statement with its share
(`share_of_selected_pay_percent`), the selected total, final
count, and cost on every row. Beside the shares stands their
median share (the middle share, or the mean of the two middle
shares for an even count, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location), on the screen,
the printable sheet, and every CSV row as
`median_selected_share_percent`; undefined when no share is
defined, and
no typical share is invented.
The printable sheet carries the same selected statements, total,
final count, and cost for paper or PDF, with signature lines; it
refuses printing with no selection, a cancelled statement, or
mixed currencies, by name like the CSV.

Sources: the verified references are collected in
[sources.md](sources.md).
