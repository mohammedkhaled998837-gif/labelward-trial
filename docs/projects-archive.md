### 12. Projects, archive, and retention

This page explains projects, archiving, and retention, none of which the program invents for you.

Owner: the QA lead. Project grouping and retention have no
external source, so the program invents neither: every import
asks the batch's project — an existing project, a new project by
name, or explicitly **No project** (counted as **Unassigned**) —
with nothing preselected, and an unanswered import is refused
with 0 imported. The project answer is read as typed: an
existing-project id written in a spelling nobody chose as a plain
id (`existing:1_0`, `existing:+1`) or carrying a control
character is refused by name, importing 0 at import and changing
nothing when a batch changes project. The **Projects** page creates, renames (history
kept), merges (batches move; unmerge moves them back), and
withdraws/restores projects; a project with batches cannot be
withdrawn or deleted. The printable projects sheet and its CSV read
the same project list and history as the screen, with merged and
withdrawn projects named. Beside the batch counts the screen, sheet,
and every CSV row (`median_batches_per_active_project`) carry the
median batches per active project: the middle batch count over
active projects (mean of the two middle counts for an even count),
each active project weighted equally including one holding no
batches, after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location. Merged and withdrawn projects stay
out; with no active project it is undefined, never 0, and no
typical project size is set for you. Beside it the screen, sheet,
and every CSV row (`median_history_entries_per_active_project`)
carry the median history entries per active project: the middle
recorded-history entry count over active projects (mean of the
two middle counts for an even count), each active project
weighted equally, after the same NIST/SEMATECH 1.3.5.1
definition. Merged and withdrawn projects stay out; with no
active project it is undefined, never 0, and no typical number
of changes is set for you. Beside it the screen, sheet,
and every CSV row (`median_active_projects_per_creator`)
carry the median active projects per creator: the middle
active project count per named creator (mean of the two
middle counts for an even count), each such creator weighted
equally, after the same NIST/SEMATECH 1.3.5.1 definition.
Merged and withdrawn projects stay out; with no active
project it is undefined, never 0, and no typical project
count is set for you. The **Printable project history**
register prints every recorded project change with its old and new
value, who did it, and the written reason, with the same register
as CSV, read from the same history rows as the Projects screen. Beside the register counts, the printable register and every CSV row (`median_project_history_entries_per_actor`) show the median project history entries per actor: the middle recorded project history entry count per actor named in the register, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). An entry with no recorded actor stays outside the median, an actor with no recorded entry is not invented as a zero, with no named actor at all it is undefined, never 0, and no typical entry count is imposed. The
**Printable batch project** sheet and its CSV print one batch's
current project and its own recorded project changes, read from the
same batch and history rows as the batch screen. Beside the change count, the
sheet and every CSV row (`median_batch_project_changes_per_actor`)
show the median project changes per actor for this batch: the
middle recorded project-change count per actor named on this
batch, each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1). A change with no recorded actor stays outside the
median, an actor with no recorded change on this batch is not
invented as a zero, with no named actor at all it is undefined,
never 0, and no typical change count is imposed. Project identity is canonical (NFC,
Unicode format characters removed, whitespace runs collapsed,
case-insensitive) and names cap at 300 characters, so look-alike spellings cannot split one
project into two; issued-period notes cap at 50,000 characters.
A project name typed with a control character is refused by name,
with its U+XXXX code, on creating, on renaming, and when a new
project is named at import or when a batch changes project, and
nothing is saved — it is never silently dropped or stored
invisibly. The same refusal covers who creates or renames a
project, the rename reason, and the actor and written reason on
merging, unmerging, withdrawing, restoring, and changing a batch's
project: a control character is refused by name with its U+XXXX
code and nothing changes, never silently dropped or stored
invisibly in project history (tab is allowed, and line breaks in
the written reason).
An optional batch or instruction-version id typed with a control
character is refused by name with its U+XXXX code and nothing is
saved — a control-only value is never read as leaving the field
blank. The same caps cover training session/bar names and who set them up,
fiscal-year and period-issue actors and reasons, project and
correction withdraw actors and reasons, and labeler left/return
reasons and who recorded them: names and actors cap at 300
characters, written reasons at 50,000. Assigning a batch to a
withdrawn project is refused naming the project as withdrawn.
Refusals name the actual length and limit and save nothing. Project changes are atomic: if two merges
race (A into B and B into A, or one project into two targets),
exactly one wins and the other is refused by name — no merge
cycle and no double merge history is left behind. A batch's
project can be changed from its page with a reason; after its month is issued the issued report
stays frozen and the Periods page shows a then / now / delta
project line. Month, quarter, and year reports carry a project
split table (imported / delivered / ready / excluded / unlabeled,
detection delivered as a count never pooled into agreement,
classification finals by provenance and label, compared/agreed
original; a project with no compared answers says "not
measurable"). Rows plus Unassigned sum to Total exactly, checked
before issuing; a broken identity refuses issue naming both
sides. Example: Project A 100 + Project B 50 + Unassigned
14 = 164 imported, 161 delivered, 3
excluded ([fixtures/annual/projects.csv](../fixtures/annual/projects.csv)).

Only an **issued** fiscal year can be archived, from the
**Periods** page: you choose the folder and the
keep-until (retention) date, nothing preselected, and no
purge is ever scheduled. The bundle holds a whole-database
copy (SQLite backup
API, https://sqlite.org/backup.html), the issued report files,
delivery files, and `manifest.json` with file SHA-256 hashes,
counts, fiscal settings, retention date, and totals reconciled
to the issued year. It is verified
immediately (`integrity_check`,
https://sqlite.org/pragma.html#pragma_integrity_check);
a failed verification names the file/count and the year is not
marked archived. Verify again any time from the Periods page;
a **restore drill** restores the bundle to a separate
copy (never over the live database), regenerates the year
totals, and records date, who, and result — a failed drill
is recorded
as failed. Retention can be changed with a reason, the old date
kept in history; archiving again makes a new version beside the
old. Archiving the same year twice at the same moment keeps
exactly one bundle and archive record; the other attempt is
refused by name and nothing is overwritten. Deleting live
year data is final and gated: a verified archive must exist **and** today must be after the retention
date, and you type the fiscal year plus a reason. A tombstone
keeps the year, archive location, manifest hash, who/when/why,
and the shared labelers, projects, and instruction sets
retained; other years are unchanged. The fiscal year, archive
folder, who archives, and the archive note, and the drill
target and who runs the drill, are read as typed: a control
character (except tab, and line breaks in the note) is refused
naming the field and its code, and nothing is archived,
written, or recorded. The **Printable archives and tombstones**
register prints every archived year with its retention,
verification, and drill state and every deleted year with its
manifest hash and who/when/why, with the same register as CSV,
read from the same rows as the Periods screen. Beside the
register, the Periods screen, the printable register and every
CSV row (`drill_share_percent`) show the drill share: archives
with a recorded restore drill over all archives, two decimals
half-up; with no archive it is undefined, never 0, archives
with no drill yet are a true 0.00%, and no drill-share target
is imposed. Beside it, the same screen, printable register and
every CSV row (`median_archives_per_creator`) show the median
recorded archive count per named creator, each such creator
weighted equally (the middle count, or the mean of the two
middle counts for an even creator count; NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location); an archive with no recorded creator stays outside
the median with no creator invented for it, a creator with no
archive is not invented as a zero, with no named creator the
median is undefined, never 0, tombstones stay outside, and no
typical archive count is invented. The **Printable
year-archive decisions** register prints every recorded
year-archive decision (archived, retention changed, restore
drill, deleted) newest first with the same register as CSV,
read from the same events the decisions recorded, so an earlier
retention date and who changed it stay on paper. Beside the
register counts, the printable register and every CSV
row (`median_year_archive_decisions_per_actor`) show the
median year-archive decisions per actor: the middle recorded
year-archive decision count per actor named in the register,
each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a decision with no recorded actor stays outside
rather than being invented as a named actor, an actor with no
recorded decision is not invented as a zero, with no named
actor at all it is undefined, never 0, and no typical decision
count is imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
