### 13c. Item questions, labeler questions and flags

This page explains labeler questions and flags on items, and how the leader answers them.

Open **Item questions**. A labeler assigned to an item writes a
question or flags the item — the kind is the labeler's own choice,
nothing is preselected — and the leader answers it on the same
page. Only an assigned labeler can write on an item; a note from
anyone else, an unknown kind, a blank note, or the same standing
note twice is refused by name and nothing is saved. The page shows
open and answered counts and the answered percent over the standing
notes; with no standing notes the percent is **undefined**, never
0. Beside it sits the median answer time in hours, the middle
answered-at minus created-at duration over the standing answered
notes (the mean of the two middle values for an even count), after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; open, reopened, and withdrawn notes stay
outside, no standing answered note means the median is
**undefined**, and no answer-time target is applied. **Notes CSV**
exports one row per note with its state, answer, and
`median_answer_hours` on every row. **Printable item questions
sheet** prints the same counts, median, and notes as a clean sheet
for paper or PDF, withdrawn notes named and outside the counts,
with no target share applied. Reopen an answered note, or withdraw
and restore a note, with a reason, all from the screen; a withdrawn
note refuses answers until restored, and restoring is refused while
the same standing note already exists, so nothing is counted twice.
**Printable item-note decisions** prints every note written,
answered, reopened, withdrawn, and restored, newest first, with a
matching CSV, so an answer cleared by reopening stays on record.
The register and every CSV
row (`median_item_note_decisions_per_actor`) show the median
recorded item-note decision count per actor named in the
register — the
middle count, or the mean of the two middle counts for an even
actor count, each such actor weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a decision with no recorded actor stays
outside the median, no named actor at all is undefined, never
zero, and no typical decision count is imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
