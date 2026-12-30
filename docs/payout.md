### 13d. Payout batch, paying a statement line by line

From a pay statement, **Create payout batch from this statement**
copies the active entry amounts into payout lines under a batch
reference and payment method you type — no method, date, or
reference is preselected or invented, because no source can choose
how you pay. Correcting the statement afterwards does not move the
copied amounts. One standing batch per statement: a second is
refused naming the first, so nobody is paid twice by accident, and
a cancelled or empty statement is refused by name. A cancelled
batch that already has paid lines also blocks a new batch, refused
naming who was paid how much under which payment reference:
restore that batch instead, or restore it, mark the line pending
with a reason if the money came back, and cancel it again. Each line is
pending until you mark it paid with the paid date, who paid it, and
the payment reference; marking it pending again takes a reason.
The batch page shows total, paid, remaining, and the paid percent
(Decimal; a zero-total batch shows **undefined**), beside the
**median line amount**: the middle line amount (the mean of the
two middle amounts for an even count, exact Decimal), paid and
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
