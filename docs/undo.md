### Undo and correct, from the screen

This page explains how entries made from the screen are undone or corrected from the screen.

Every screen field is read as typed before it is trimmed: a
control character in a posted field (except tab, and line breaks
in long text) is refused naming the field and its U+XXXX code,
and nothing is saved — it is never silently trimmed away so the
clean spelling saves. Import reversed (delete batch, typing its name) and re-imported;
batch and labeler renamed; swapped labeler names corrected; labeler
records merged and the merge undone (who swaps, merges, or
undoes is read as typed: a control character in that name is
refused by name and code, and nothing changes);
the **Printable labeler name swaps** register
(`/labelers/name-swaps/print`, CSV at `/labelers/name-swaps.csv`)
prints every recorded name swap newest first with who corrected
it (not recorded named), from the same recorded swaps, and
printing swaps nothing back. The register and every CSV row (`median_name_swaps_per_actor`) show the median recorded name swap count per recorded actor named in the register — the middle count, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a swap with no actor recorded is not grouped under an invented actor, no recorded actor at all is undefined, never zero, and no typical swap count is imposed; the **Printable labeler merges** register prints every merge
newest first with standing or undone named and who merged,
with the same register as CSV, read from the same rows as the
Labelers screen. The register and every CSV row
(`median_standing_labeler_merges_per_kept_labeler`) show the
median standing merge count per kept labeler named by a standing
merge in the register — the middle count, or the mean of the two
middle counts for an even kept-labeler count, each such kept
labeler weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an
undone merge stays outside the median, a kept labeler with no
standing merge is not invented as a zero, no standing merge at
all is undefined, never zero, and no typical merge count is
imposed; the **Printable labeler merge decisions**
register (`/labelers/merge-decisions/print`, CSV at
`/labelers/merge-decisions.csv`) lists every recorded merge and
undo newest first with who decided, from the same recorded
events, so who undid a merge keeps its paper trace. The register
and every CSV row (`median_labeler_merge_decisions_per_actor`)
show the median recorded labeler merge decision count per actor
named in the register — the middle count, or the mean of the
two middle counts for an even actor count, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision
with no actor recorded is not grouped under an invented actor,
no named actor at all is undefined, never zero, and no typical
decision count is imposed; label added, removed (only when
unused — removal in use is refused, naming the tasks), or renamed
everywhere with the old name in history; pending assignment removed
or reassigned (the new labeler starts blind) — except an assignment
whose label was withdrawn: the withdrawn answer is kept in history,
so removing that assignment is refused by name and nothing is
removed; label corrected or
withdrawn; cancelled task un-cancelled by submitting a real label;
adjudication changed with a new reason or undone (after delivery,
only through the versioned correction above, which can itself be
withdrawn); single-label acceptance undone; send-back recalled or its note edited; a leaving
record undone by reactivating the labeler; quality bar
changed or cleared; task excluded and un-excluded; delivery superseded
by a corrected delivery; instruction version withdrawn while unused or citation corrected with a reason; error cause cleared; training answer withdrawn, bar corrected, session cancelled and reopened. Undoing twice is recognised as already done,
not applied twice. Every batch page and task page shows its history:
who, when, and the reason or note where one was required.

Sources: the verified references are collected in
[sources.md](sources.md).
