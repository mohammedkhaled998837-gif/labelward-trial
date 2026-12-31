### 13d. Payout batch, paying a statement line by line

This page explains paying a statement line by line through a payout batch.

From a pay statement, **Create payout batch from this statement**
copies the active entry amounts into payout lines under a batch
reference and payment method you type — no method, date, or
reference is preselected or invented, because no source can choose
how you pay. Correcting the statement afterwards does not move the
copied amounts, and the batch screen, printable sheet, and CSV
always stand the copied total beside the statement total as it
reads now with the exact difference between them, so the copied
remaining never reads as the corrected amount still owed.
If an entry is cancelled after the batch was created, its copied line is
named on the batch screen, printable sheet, and CSV as a cancelled
statement entry with the reason, and marking that line paid is refused
naming the amount until the entry is restored on the statement, so
cancelled work never stays silently payable. If the whole
statement is cancelled after the batch was created, its copied
lines are named on the batch screen, printable sheet, and CSV as
belonging to a cancelled statement with the reason, and marking
any line paid is refused naming the amount until the statement
is restored on the statement screen, so a cancelled statement
never stays silently payable through its copied lines.
Refusals that stop money being paid twice (paying a paid line
again, a second standing batch, cancelling a batch with paid
lines) name the amount at stake. One standing batch per statement: a second is
refused naming the first, so nobody is paid twice by accident, and
a cancelled or empty statement is refused by name. A cancelled
batch that already has paid lines also blocks a new batch, refused
naming who was paid how much under which payment reference:
restore that batch instead, or restore it, mark the line pending
with a reason if the money came back, and cancel it again. Each line is
pending until you mark it paid with the paid date, who paid it, and
the payment reference; marking it pending again takes the return
reason and the returned date; the original paid date and payment
reference are not erased, and the return date and reason stay on
the screen, printable sheet, and CSV even after the line is paid
again under a new reference. One bank transfer pays many people:
the same payment reference on the same paid date settles several
lines of one batch, but the same reference in another batch, or on
a different paid date, is refused by name. A returned reference
cannot settle any line again, its own included. When a line returns
a second time, the first return date, reference, original paid
date, and reason stay readable beside the latest return on the
screen, printable sheet, and CSV. A
paid date before the wage period ends is refused by name, so a
future period cannot be paid today and hours later in the period
are never missed. A paid date in the future is also refused by
name: a payment cannot already have been made tomorrow.
The batch page shows total, paid, remaining, and the paid
percent (Decimal; a zero-total batch shows **undefined**),
beside the **median line amount**: the middle line
amount (the mean of the two middle amounts for an even
count, exact Decimal), paid and
pending lines both standing in it, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
A batch with no lines has no median — undefined, never 0 — and no
typical-line target is invented. **Payout batch (CSV)** exports
one row per line with its standing plus the total, paid,
remaining, and median line amount. **Printable payout batch sheet** prints
the same lines and totals as a clean sheet for paper or PDF, a
cancelled batch named cancelled. **Printable payout batches** prints the
statement's payout batches as one clean list for paper or PDF,
the same rows the statement screen lists, cancelled batches
named with their reason and outside the standing totals, with a
matching CSV. Cancel and restore the whole batch
with a reason, from the screen; cancelling a batch with any paid
line is refused naming each paid labeler and payment reference —
mark the paid lines pending again first, so cancel-and-recreate
cannot pay anyone twice.

Sources: the verified references are collected in
[sources.md](sources.md).

A labeler who already has hours in another statement for an
overlapping period is named with that statement's number and her
hours there; adding her to a second statement needs the
confirmation mark and a written reason, and is not refused
outright. After a statement is paid, a correction upward is paid
by a supplement batch carrying only the difference between what
each person is owed on the statement now and what that person was
already paid on the same statement (zero for everyone else), even
when the paid entry was cancelled and written again under a new
entry; a correction downward shows the
overpaid amount on the statement and creates no payout there: the
overpaid amount is deducted as a dated negative line, naming the
statement it was overpaid on and the correction date, from the
next payout batch paying that labeler in the same currency, capped
at what that batch pays them so any rest carries to the payout
after, and never deducted twice. The paid batch and the closed
month do not move.
Cancelling an entry that was already paid counts the same way:
the refusal names that paid amount as overpaid with the
statement's correction difference, never paid in full at zero,
while another labeler's upward correction is still paid in
full and is not netted against it.
