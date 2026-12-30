### 9. After the report: instructions, repeated errors, training

This page explains labeling instruction versions, repeated errors, and
training after the quality report.

**Instructions** page: you write the labeling instructions for a
label set as a named set. Version 1 is in force when you create it;
each later version is written with its reason and stays *upcoming* —
shown as upcoming, never retro-applied — until you put it in force
for batches attached from then on. Attach a version to a batch on
its page before assigning; every assignment records the version in
force, and the quality report, delivery, and month report keep
citing that version after newer ones activate. A version is never
edited: a typo correction is a new version with its reason. An
unused version can be withdrawn; withdrawing a cited version is
refused. Detaching is the undo before assignment; after assignment
the citation is corrected only by attaching the right version with
a written reason (submitted work keeps the version it was done
under). Owner: the QA lead writes the text and decides when a
version comes into force; there is no external source for your
instructions, so the program invents none. The **Printable
labeling instructions sheet** and **Instructions CSV** carry every
set and version as recorded, with upcoming and withdrawn versions
named as such so a printed copy never reads as the version batches
cite. Beside the set and version counts, the Instructions screen,
the printable sheet and every CSV
row (`median_versions_per_instruction_set`) show the median
version count per instruction set: the middle version count
per set, or
the mean of the two middle counts for an even set count, each set
weighted equally and every recorded version counted whatever its
status (NIST/SEMATECH e-Handbook 1.3.5.1); with no instruction set
at all it is undefined, never zero, and no typical version count
is imposed. Each batch page also prints its own citation — the attached
version with its text and every version its assignments cite, or
none recorded named as such — as the **Printable batch
instructions** sheet and **Batch instructions (CSV)**, reading the
same citation the batch screen shows. Beside it, a **Printable
instructions history**
register (`/batch/<id>/instructions-history/print`, CSV at
`/batch/<id>/instructions-history.csv`) lists every
recorded attach, citation correction, and detach newest
first with who
and why as recorded, from the same event log the batch screen
shows; printing it changes no citation. Beside the register
counts, the printable register and every CSV
row (`median_instruction_history_events_per_actor`) show
the median instruction-history events per actor in that
batch: the middle
recorded attach or detach event count per actor named in the
register, or the mean of the two middle counts for an even actor
count, each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); an event with no recorded actor stays outside the
median, an actor with no recorded instruction-history event is
not invented as a zero, with no named actor at all it is
undefined, never zero, and no typical event count is imposed.
The **Printable
instruction-attachment decisions across batches**
register (`/instruction-attachment-decisions/print`, CSV at
`/instruction-attachment-decisions.csv`) lists every
recorded instruction attach and detach across batches as
recorded, newest
first, so who attached or detached each batch's instruction
version keeps its paper trace. Beside the register counts, the
printable register and every CSV
row (`median_instruction_attachment_decisions_per_batch`)
show the median instruction-attachment decisions per batch:
the middle
recorded attach/detach decision count per batch named in the
register, each such batch weighted equally (NIST/SEMATECH
e-Handbook 1.3.5.1); a batch with no recorded
instruction-attachment decision is not invented as a zero, with
no decision at all it is undefined, never 0, and no typical
decision count is imposed. Beside it, the printable register and
every CSV
row (`median_all_instruction_attachment_decisions_per_actor`)
show the median instruction-attachment decisions per actor
across batches: the middle recorded attach/detach decision
count per actor named in the register, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
decision with no recorded actor stays outside the median,
an actor with no recorded
decision is not invented as a zero, with no named actor at all
it is undefined, never 0, and no typical decision count is
imposed. The **Printable
instruction decisions** register (`/instructions/decisions/print`,
CSV at `/instructions/decisions.csv`) lists every recorded set
creation and version addition, activation, and withdrawal as
recorded, newest first, so who put each version in force or
withdrew it keeps its paper trace. Beside the register counts,
the printable register and every CSV
row (`median_instruction_decisions_per_actor`) show the
median instruction decisions per actor: the middle recorded
set-creation/version-addition/activation/withdrawal decision
count per actor named in the register, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
recorded actor stays outside the median, an actor with no
recorded decision is not invented as a zero, with no named actor
at all it is undefined, never 0, and no typical decision count
is imposed. Duplicate labels in a
set are refused by name, label order does not matter when matching
a batch, a version choice that is not a plain version number (for
example a superscript digit, which looks numeric but is not a
version id) is refused by name with nothing attached, attaching
the version already attached is refused without
touching the recorded citation history, and the page shows who put
a version in force (and when) and who withdrew it (and why). Instruction text, version reasons, and the names of who wrote, activated, withdrew, attached, or detached a version are read as typed: a control character (for example a vertical tab at either end) is refused by name with its U+XXXX code and nothing is saved, while tab, line breaks in the long texts, and Arabic pass whole.

**Repeated errors** page: an error is an original answer that
differs from an agreed or adjudicated final. Patterns group by
labeler, chose → final label pair, and instruction version, with
task ids, batches, and adjudication reasons, so the same error
before and after an instruction change is counted separately per
version. The program offers no diagnosis: cause categories are
your own taxonomy, named by you and recorded per pattern, with
counts by cause × labeler × version and uncategorised errors
counted in the open. A cause can only be recorded for an error
pattern that exists on that page — a chose → final pair with no such
pattern is refused by name, so no ghost cause can block removing a
category — and clearing a cause needs a named actor. Instruction-set
and cause-category names follow the same identity as labelers and
labels (letter case, Unicode format characters, and whitespace
spelling ignored, 300-character cap named with its length), and an instruction label set cannot hold
two case variants of one label. Clearing a cause, renaming a category, and
removing an unused category are screen actions; removing a
category in use is refused. Cause-category names and the names of who
named, renamed, or removed a category or recorded or cleared a cause
are read as typed: a control character (for example a vertical tab at
either end) is refused by name with its U+XXXX code and nothing
changes, while tab and Arabic pass whole. Detection batches are
excluded from label-error patterns and counted, as no box-match rule is claimed.
Beside the uncategorised and total counts, the screen, the
printable sheet, and every CSV row (`median_pattern_errors`)
show the **median pattern size**: the middle pattern count (the
mean of the two middle counts for an even number of patterns),
each pattern weighing equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
No pattern means undefined, never 0, and no typical pattern
size is imposed. Beside your cause categories, the screen, the
printable cause-category sheet, and every cause-category CSV
row (`median_category_errors`) show the **median categorised
errors per named category**: the middle per-category
count (the mean of the two middle counts for an even
number of named categories),
each named category weighing equally including a not-used-yet
category at a real 0, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Uncategorised
errors stay outside; no named category means undefined, never 0,
and no typical category size is imposed. Beside it, the screen,
the printable cause-category sheet, and every cause-category CSV
row (`median_category_patterns`) show the **median error
patterns per named category**: the middle per-category pattern
count (the mean of the two middle counts for an even number of
named categories), each named category weighing equally
including a not-used-yet category at a real 0, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Uncategorised patterns stay outside; no
named category means undefined, never 0, and no typical
category pattern count is imposed.
The same patterns print as a clean sheet (Printable repeated errors
sheet on that page) and download as CSV with the same counts, causes,
and uncategorised total. The cause-category register itself — who
named each category, when, and whether it is in use or not used yet —
prints as its own clean sheet (Printable cause categories) and
downloads as CSV with the same rows. Every pattern-cause decision
— recorded or cleared, by whom, newest first — prints as the
Printable pattern-cause decisions
register (`/errors/cause-decisions/print`, CSV at
`/errors/cause-decisions.csv`), reading the same
recorded/cleared events as the Repeated errors screen.
Beside the register counts, the printable register and
every CSV row (`median_cause_decisions_per_actor`) show
the median pattern-cause decisions per actor: the middle
recorded pattern-cause
recording/clearing decision count per actor named in the register,
each such actor weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a decision with no recorded actor stays outside the
median, an actor with no recorded decision is not invented as a
zero, with no named actor the median is undefined, never 0, and no
typical decision count is imposed. Every cause-category
change — renamed or removed, by whom, newest first — prints as
the Printable cause-category changes
register (`/errors/category-changes/print`, CSV at
`/errors/category-changes.csv`), reading the same
renamed/removed events as the Repeated errors screen.
Beside the register counts, the printable register and
every CSV row (`median_cause_category_changes_per_actor`)
show the median cause-category changes per actor: the
middle recorded cause-category renamed/removed change
count per actor named in the register, each such actor
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A
change with no recorded actor stays outside the median
rather than being invented as a
named actor, and an actor with no recorded change is not invented
as a zero; with no named actor at all the median is undefined,
never zero, and no typical change count is imposed.

**Training** page: build a session for a labeler from adjudicated
disagreements they took part in (all batches, or one batch you
choose). They re-label those tasks blind — the final and the
adjudication reason are not shown on the exercise screen. Before
is their original match on exactly those tasks; after is the blind
re-label match on the same tasks, both with denominators, so the
measurement is comparable. The bar is named and set by
you (nothing preselected) and is judged only when the
whole set is answered. Attendance is marked by name
before completion.
Answers can be withdrawn and re-answered, unanswered exercises
removed with a reason, the bar corrected with a reason (the old
bar stays in events), and a session cancelled and reopened.
The session and bar names, who set the session up, marked
attendance, completed or cancelled it, removed an exercise, and the
cancel and removal reasons, who reopens a session and the reopening
reason, and the corrected bar name, correction reason, and who
corrects it are read as typed: a control character
other than tab (line breaks allowed in the reasons) is refused naming
the field and its code, and nothing changes. The bar percent, at
creation and at correction, is likewise read as typed: only a plain
percent (digits with an optional fraction, Arabic-Indic digits
included) is accepted, so a spelling like `8_0`, `8e1`, or a control
character around the digits is refused naming the typed value and
nothing is created or corrected. Training answers live
apart from production: finals, agreement, and profiles do not move. Results appear on the session page, the
training list, and the month report. The session page links a
printable training sheet and the same sheet as CSV: the same
before/after counts and bar as the screen, each exercise with the
original and blind re-label answers, and never the adjudicated
answer or its reason, so the sheet stays blind on paper; an
unanswered set prints its after share undefined, never 0. The
training list itself prints as a clean sheet (Printable training
sessions on that page) and downloads as CSV with the same sessions,
before/after counts, and bars, cancelled sessions named with their
reason and still blind. The training list, its printed sheet, and
its CSV (column `median_improvement_points` in every row) also show
the median improvement: the median after-minus-before change in
percentage points over completed sessions only, the middle
value after sorting or the mean of the two middle
values (NIST/SEMATECH e-Handbook 1.3.5.1;
[docs/sources.md](sources.md)), undefined when no session
is completed, with no improvement target
set. The **Printable training decisions**
register (`/training/decisions/print`, CSV at
`/training/decisions.csv`) lists every recorded training creation,
cancellation, reopening, and completion as recorded, newest first,
so a cancelled-then-reopened session keeps its paper trace.
Beside the register counts, the printable register and every CSV
row (`median_training_decisions_per_actor`) show the median
training decisions per actor: the middle recorded training
creation/cancellation/reopening/completion decision count per
actor named in the register, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision
with no recorded actor stays outside the median, an actor
with no recorded
decision is not invented as a zero, with no named actor at all it
is undefined, never 0, and no typical decision count is imposed.

Sources: the verified measure references are collected in
[sources.md](sources.md).
