### 13b. Shift handover, open items for the next shift

This page explains shift handover and the open items passed to the next shift.

Open **Shift handover** and write the handover yourself: the
shift, who hands over to whom, a note, and each open item with a
named owner. No source can choose your open items, so nothing is
preselected — a blank shift, name, note, item, or owner, a second
standing handover for the same shift between the same people, or
the same item twice in one handover is refused by name and
nothing is saved. The incoming shift acknowledges the handover
once (a second acknowledgement is refused), then closes items as
they finish; a closed item can be reopened with a reason. The
page shows open and done counts and the done percent over the
standing items; a handover with no standing items shows the
percent **undefined**, never 0. **Items CSV** exports one row per
item with its owner and state, and the **Printable shift handover
sheet** prints the same handover for the incoming shift to sign,
with withdrawn items named outside the counts. The **Printable
shift handovers sheet** and **Handovers CSV** carry the whole list
as recorded, with totals over standing handovers only and
withdrawn handovers named outside them. Beside the totals, the
**median done percent** is the middle done share of the standing
handovers with standing items, each handover weighing equally
(mean of the two middle values for an even count; NIST/SEMATECH
e-Handbook 1.3.5.1), on the screen, the sheet and every CSV row
(`median_done_percent`); withdrawn handovers and handovers with
no standing items stay outside it, and it is **undefined** when
none remain. No done-share target is applied. Beside it, the
**median items per standing handover** is the middle
open-plus-done count of the standing handovers, each weighing
equally including one with no items at a true 0 (mean of the two
middle values for an even count; NIST/SEMATECH e-Handbook
1.3.5.1), on the screen, the sheet and every CSV row
(`median_items_per_handover`); withdrawn handovers stay outside
it, and it is **undefined** when no standing handover remains.
No typical item count is applied. Beside it, the **median
handovers per creator** is the middle standing-handover count
per named creator, each named creator weighing equally (mean of
the two middle values for an even count; NIST/SEMATECH
e-Handbook 1.3.5.1), on the screen, the sheet and every CSV row
(`median_handovers_per_creator`); withdrawn handovers stay
outside it, a creator with no standing handover is not invented
as a zero, and it is **undefined** when no named creator
remains. No typical handover count per creator is applied. The
**Printable open
handover items** register (`/handover/open-items/print`, CSV at
`/handover/open-items.csv`) lists every still-open item of every
standing handover with its owner, done and withdrawn items and
withdrawn handovers counted named outside it. Beside its counts,
the register and every CSV row (`median_open_items_per_owner`)
show the median open items per named owner: the middle open-item
count per named owner, each such owner weighing equally (mean of
the two middle counts for an even count; NIST/SEMATECH e-Handbook
1.3.5.1); done and withdrawn items and withdrawn handovers stay
outside it, an owner with no open item is not invented as a zero,
and it is **undefined** when no named owner remains. No typical
open-item count is applied. The **Printable
handover decisions** register (`/handover/decisions/print`, CSV
at `/handover/decisions.csv`) lists every handover creation and
withdrawal as recorded, newest first, so a withdrawn-then-restored
handover keeps its paper trace. Beside the register counts, the
printable register and every CSV row
(`median_handover_decisions_per_actor`) show the median handover
decisions per actor: the middle recorded handover
creation/withdrawal decision count per actor named in the
register, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1). A decision with no recorded actor stays
outside the median, an actor with no recorded decision is not
invented as a zero, with no named actor at all it is undefined,
never 0, and no typical decision count is imposed. Withdraw or
restore a handover or an item with a reason, all from the screen; a withdrawn handover
refuses new items, closing, and acknowledgement until restored,
and restoring is refused while a standing duplicate exists, so
nothing is counted twice.

Sources: the verified references are collected in
[sources.md](sources.md).
