### Gold known-answer tasks

This page explains known-answer gold tasks and how labelers are scored against them.

On a classification batch's **Gold tasks** page, mix in tasks whose
answer you already know: add one by hand, or import a CSV with header
`external_id,text,expected_label`. The expected answer is yours to
supply — the program invents none — and must be in the batch's label
set. Any wrong line (unknown expected label, duplicate task id,
blank field) refuses the whole file, names every line, and imports
0 gold tasks. Assign the gold tasks to the labelers you choose; they
appear in each labeler's queue like any other task, spread through
the batch, with no mark and no expected answer shown. The gold page
shows each labeler's score as correct / answered over active gold
tasks, with assigned and answered counts beside it; nothing answered
yet shows the score as undefined, and the program sets no pass bar —
what a score means is your decision. Beside the scores stands the
median labeler gold score: the middle correct / answered score over
the labelers who answered (mean of the two middle scores for an even
count), each labeler weighted equally, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location. A
labeler who answered nothing stays out, with nobody answered it is
undefined, never 0, and no pass bar is set. It rides on every row
of the scores CSV and the printable report CSV as
`median_labeler_score_percent`. Scores download as CSV from the
same page. The **Gold item difficulty** page ranks the active gold
tasks themselves, hardest first, by correct / answered over the same
current answers, with the wrong answers given beside each task — so
a task everyone misses the same way, which may be mis-keyed or badly
worded, stands out. A gold task nobody answered yet has no rate
(undefined, never 0) and lists after every answered task; withdrawn
gold tasks stay out of the ranking and are counted beside it, and no
difficulty band is applied. The median gold-task correct rate sits
beside the overall correct rate: the median weights every answered
active task equally, while the overall rate weights every answer
equally, and with nothing answered the median is undefined, never 0.
Beside them, the median answered per active gold task is the middle
answered count over every active task, unanswered tasks included at
a real 0 and withdrawn tasks out (mean of the two middle counts for
an even number of active tasks), after the NIST/SEMATECH e-Handbook
of Statistical Methods, section 1.3.5.1; with no active gold task it
is undefined, never 0, and no typical answer-count target is set.
The CSV carries it on every row as
`median_answered_per_active_gold_task`.
The ranking downloads as CSV in the same
order and opens as a **Printable gold difficulty** sheet — one clean
page, hardest first, with no editing controls, ready to print or
save as PDF and sign by hand. The **Gold coverage per label** page groups the same active
gold tasks by expected label over the batch's whole label set, gaps
first: a label with no active gold task is named uncovered, because
gold never tests it however good a labeler's score looks, and
withdrawing a label's last gold task uncovers it until restored.
Each label shows its active and withdrawn gold tasks, its share of
the active gold set, and correct / answered over the same current
answers; a share or rate with nothing behind it is undefined, never
0, and the program sets no minimum gold per label. Beside the
covered count stands the median active gold tasks per label over
the whole label set, uncovered labels included at zero — the
middle count, or the mean of the two middle counts for an even
number of labels, after the NIST/SEMATECH e-Handbook of
Statistical Methods, section 1.3.5.1 — so a typical label's gold
depth is visible next to the gaps. The coverage
downloads as CSV in the same order and opens as a **Printable gold
coverage** sheet — one clean page, gaps first, with no editing
controls, ready to print or save as PDF and sign by hand. The **Printable gold report**
puts the summary, the per-labeler scores, the hardest tasks and
the coverage per label on one clean page with no editing controls
or navigation, ready to print or save as PDF and sign by hand,
and the same report downloads as one combined CSV (summary,
labeler, task and label rows). It reads the same scores,
difficulty and coverage as the screens above, so the printed
copy cannot disagree with them, and it sets no pass bar either.
The **Printable gold tasks register** lists every gold task
itself — expected answer, status with withdrawn ones named, and
correct / answered of assigned — on one clean page with the same
rows as CSV, reading the same gold list as the gold screen.
Beside the register counts, the printable register and every
CSV row (`median_gold_answered_per_active_task`) show the
median answered per active gold task in that batch: the middle
answered count per active gold task, each such task weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A withdrawn gold
task stays listed and stays outside the median, an active gold
task nobody answered counts its recorded zero, with no active
gold task at all it is undefined, never 0, and no typical
answered count is imposed.
Beside it, the printable register and every
CSV row (`median_answered_per_gold_task`) show the median
answered per gold task in that batch: the middle answered count
per gold task in the register, active or withdrawn, or the mean
of the two middle counts for an even task count, each such gold
task weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a gold
task nobody answered counts its recorded zero, with no gold task
at all it is undefined, never zero, and no typical answered
count is imposed.
Beside it, the printable register and every
CSV row (`median_correct_per_gold_task`) show the median
correct per gold task in that batch: the middle correct count
per gold task named in the register, active or withdrawn, or
the mean of the two middle counts for an even task count, each
such gold task weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a gold task nobody answered correctly counts its
recorded zero, with no gold task at all it is undefined, never
zero, and no typical correct count is imposed.
Beside the register counts, the printable register and every
CSV row (`median_assigned_per_gold_task`) show the median
assigned per gold task in that batch: the middle assigned count
per gold task named in the register, active or withdrawn, or
the mean of the two middle counts for an even task count, each
such gold task weighted equally (NIST/SEMATECH e-Handbook
1.3.5.1); a gold task assigned to nobody counts its recorded
zero, with no gold task at all it is undefined, never zero, and
no typical assigned count is imposed.
Beside it, a **Printable restored gold tasks** register
(`/batch/<id>/restored-gold/print`, CSV at
`/batch/<id>/restored-gold.csv`) lists every gold task restored
after withdrawal newest first with its detail as recorded, from
the same event log the batch screen shows; printing it restores
nothing. Beside the register counts, the printable register and
every CSV row (`median_restored_gold_per_actor`) show the median
restored gold tasks per actor in that batch: the middle recorded
gold-task restore count per actor named in the register, or the
mean of the two middle counts for an even actor count, each such
actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
restore with no recorded actor stays outside the median, an actor
with no recorded restore is not invented as a zero, with no named
actor at all it is undefined, never zero, and no typical restore
count is imposed.
Beside it, a **Printable gold events register** (`/batch/<id>/gold-events/print`, CSV at `/batch/<id>/gold-events.csv`) lists every gold decision — added, imported, assigned, withdrawn and restored — newest first with who decided and why as recorded, from the same event log the batch screen shows; printing it changes no gold task. Beside the register counts, the printable register and every CSV row (`median_gold_events_per_actor`) show the median gold events per actor in that batch: the middle recorded gold event count per actor named in the register, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); an event with no recorded actor stays outside the median, an actor with no recorded gold event is not invented as a zero, with no named actor at all it is undefined, never zero, and no typical gold event count is imposed. The **Printable gold decisions across batches** register (`/gold-decisions/print`, CSV at `/gold-decisions.csv`) lists every recorded gold decision across batches as recorded, newest first, so who added, imported, assigned, withdrew, or restored each gold task keeps its paper trace. Beside the register counts, the printable register and every CSV row (`median_gold_decisions_per_batch`) show the median gold decisions per batch: the middle recorded gold decision count per batch named in the register, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded decision is not invented as a zero, with no decision at all it is undefined, never 0, and no typical decision count is imposed. Beside it, the printable register and every CSV row (`median_all_gold_decisions_per_actor`) show the median gold decisions per actor across batches: the middle recorded gold decision count per named actor across batches, or the mean of the two middle counts for an even actor count, each such actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a decision with no recorded actor stays outside the median, an actor with no recorded gold decision is not invented as a zero, with no named actor at all it is undefined, never zero, and no typical decision count is imposed. The **Printable gold tasks across batches** register (`/all-gold-tasks/print`, CSV at `/all-gold-tasks.csv`) lists every gold task itself across batches as recorded, newest batch first, with its expected answer, status and correct / answered of assigned, so the whole known-answer set keeps one paper trace. Beside the register counts, the printable register and every CSV row (`median_gold_tasks_per_batch`) show the median gold tasks per batch: the middle gold-task count per batch named in the register, or the mean of the two middle counts for an even batch count, each such batch weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no gold task is not invented as a zero, with no gold task at all it is undefined, never zero, and no typical gold-task count is imposed. Beside it, the printable register and every CSV row (`median_all_answered_per_gold_task`) show the median answered per gold task across batches: the middle answered count per gold task named in the register, active or withdrawn, or the mean of the two middle counts for an even task count, each such gold task weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a gold task nobody answered counts its recorded zero, with no gold task at all it is undefined, never zero, and no typical answered count is imposed.
Gold tasks never enter
agreement, per-labeler quality,
batch task counts, or delivery files and counts, and adjudicating,
accepting, or excluding a gold task is refused by name, since it
has no final to set. A gold task whose
answer turns out disputed can be withdrawn with a reason (answers
already given are kept, out of the score) and restored later; both
steps stay in the batch history. Gold tasks need an expected label,
so a detection batch refuses them by name instead of guessing boxes.

Sources: the verified references are collected in
[sources.md](sources.md).
