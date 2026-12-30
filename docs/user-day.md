# Labelward — the QA lead's day, step by step

This page explains the QA lead's working day in Labelward, step by
step, with ordinary files.

Labelward is for the person responsible for labeling quality in a team that
labels data for AI: the QA lead. It is not for training models; that is
outside the program. It records labelers' hours and computes pay from
the leader's own rates for the accountant, but it does not pay anyone.

The day below is the QA lead's working day, step by step, with ordinary
files.

Every format and every agreement measure used here has its source in
[sources.md](sources.md), next to the exact URL it was verified from. Anything that
has no source (the label set, how much overlap, what quality bar sends work
back) is a choice the QA lead makes in the program, by name — the program
never invents it and never hides behind a default.

## Before the day starts: what the QA lead decides

These are asked, not assumed:

- The **label set** for the batch (e.g. `positive`, `negative`, `neutral`,
  or the COCO categories that arrive with the file). A label that is not in
  the set is an import error, not a silent new label.
- The **overlap**: how many tasks (or what share) get labeled by two people.
  Without double-labeled tasks there is no agreement to measure, so the
  program says so plainly instead of showing a made-up number.
- The **quality bar** for sending work back (e.g. agreement with the
  adjudicated answer below a rate the QA lead sets). No bar set, no
  automatic send-back.

## Step 1 — Import a batch

The QA lead brings a batch in one of the shapes teams actually hand over:

| Input file | What it is | Source |
|---|---|---|
| Label Studio JSON export | Tasks with `data`, plus any `annotations` already done (`completed_by`, `was_cancelled`, `result[]`) | https://labelstud.io/guide/export.html |
| COCO JSON | `images[]`, `annotations[]` with `bbox` as `[x, y, width, height]`, `categories[]` | https://cocodataset.org/dataset/format-data.htm |
| CSV task list | One task per row: id, text or image reference, and any label already assigned | The team's own spreadsheet export; column names are confirmed at import, not guessed |

What happens:

- The import reads the whole file first and reports **every** error at
  once, each with its line number (CSV) or record number (JSON): missing
  field, duplicate task id, unknown label, malformed box, cancelled
  annotation, empty file.
- If nothing was imported, the program never says "success". It says how
  many records were read, how many imported, how many rejected, and why.
- Arabic and English text, and dates in more than one format, survive the
  import unchanged. Text is stored as given; the program does not
  translate, trim meaning, or reorder it.
- Annotations that arrive with the file are kept with the name/id of who
  made them (`completed_by`). A cancelled annotation
  (`was_cancelled: true`) is recorded as cancelled and never counted as a
  label.

Output of this step: a batch in the database with a name the QA lead gave
it, its tasks, its label set, and an import report they can re-read later.

## Step 2 — Assign the batch, with a double-labeled subset

- The QA lead names the labelers (they are people in the program, with
  names the lead typed — no accounts, no passwords; this is a local tool).
- Tasks are distributed among the labelers. The QA lead chooses the
  overlap subset: those tasks go to two labelers each, so agreement can be
  measured on real work, not on a separate test.
- Each labeler sees their own queue. From a labeler's queue the lead
  can open the **Printable labeler report** — standing and assignments
  by status overall and per batch on one clean page to print, save as
  PDF and sign, or download as CSV; no grade or pass bar is set. A labeler does not see the other
  labeler's answer on a shared task before submitting their own — otherwise
  the agreement number measures copying, not judgment.
- If annotations already arrived with the import, they count as those
  labelers' submitted work; the assignment fills the gaps.

Output: an assignment list (who has what, which tasks are double-labeled)
the QA lead can inspect before anyone starts.

- Before assigning more, the QA lead opens **Labeler load** and declares
  each labeler's capacity (`labeler=capacity` lines): open load is
  pending plus rework across every live batch, and nobody is judged
  against a capacity the lead did not declare — there is no default.
  The **Printable labeler load** sheet prints the same comparison
  clean for paper or PDF, to sign before assigning more.

## Step 3 — See who disagrees with whom

As work comes in, the QA lead opens the agreement view:

- **Raw agreement**: of the double-labeled tasks both labelers finished,
  on how many did they give the same label — shown as a count and a rate,
  never as a rate alone.
- **Pairwise Cohen's kappa** for each pair of labelers who share finished
  tasks: agreement corrected for the agreement expected by chance from
  each labeler's own label frequencies.
  Source: Cohen (1960), https://doi.org/10.1177/001316446002000104
- **Krippendorff's alpha (nominal)** over all labelers at once, which also
  handles tasks labeled by only some labelers and more than two labelers.
  Source: Krippendorff's computing guide (2011); exact reference and the
  published worked example in [sources.md](sources.md).
- A **disagreement list**: every double-labeled task where the labels
  differ, showing the task, each labeler's answer, and who they are. This
  list is the QA lead's work queue for step 4.
- For image boxes (COCO), disagreement is shown per image: boxes from the
  two labelers side by side with their categories, so the lead can see a
  missing box, an extra box, or a wrong category. (Whether two boxes count
  as "the same box" needs an overlap rule; that rule has no single source,
  so the QA lead sets it by name or the program reports boxes without
  claiming a match.)

If no double-labeled task is finished by both labelers yet, the view says
"no agreement measurable yet" and shows the counts. It does not show 0%,
100%, or a blank that looks like a number.

## Step 4 — Adjudicate the disagreements, with a written reason

- For each disagreement, the QA lead picks the final label (one of the
  answers given, or a different label from the set) and **writes why**.
  The reason is required: a final label with no reason cannot be saved,
  because the reason is what the labelers learn from and what an auditor
  reads later.
- Adjudication never overwrites the labelers' original answers. The task
  keeps: labeler A's answer, labeler B's answer, the final label, who
  adjudicated, when, and the reason.
- Tasks where the labelers agreed need no adjudication; their agreed label
  is the final label, marked as agreed, not adjudicated.
- The QA lead can stop halfway and come back: remaining disagreements are
  still listed, finished ones show their reason.
- The **Disagreement aging** page ages the blocking queue at an as-of
  date the lead enters (no default, nothing called late), optionally
  against the lead's own maximum wait; the **Printable adjudication
  queue** sheet prints that same aged queue for paper or PDF and
  refuses without an as-of, like the CSV.

Output: every finished double-labeled task has a final label with a
provenance (agreed, or adjudicated + reason).

## Step 5 — Know what each labeler gets wrong

Per labeler, from the adjudicated and agreed tasks:

- How many tasks they labeled, how often they agreed with the other
  labeler, and how often their answer matched the final label.
- A **confusion list**: for each label, what they chose when the final
  label was something else — e.g. "chose `neutral` 3 times when the final
  label was `negative`". This is the difference between "labeler X is
  weak" and "labeler X reads complaints as neutral", and only the second
  one can be coached.
- Cancelled annotations and unfinished tasks are counted separately and
  never mixed into the error counts.

Before trusting a gold score, the QA lead opens **Gold coverage per
label**: every label in the set with its active gold tasks, share, and
correct rate, gaps first. A label with no active gold task is named
uncovered — gold never tests it, however good the score looks — and
withdrawing a label's last gold task uncovers it until restored. The
program sets no minimum gold per label; that call is the lead's. The
coverage downloads as CSV in the same order. To hand the gold
picture over or file it, the lead opens the **Printable gold
report**: summary, per-labeler scores, hardest tasks and coverage
on one clean page with no controls, printed or saved as PDF and
signed by hand, or downloaded as one combined CSV with the same
numbers.

On a detection batch the QA lead opens **IoU disagreement review**
and types the IoU threshold: only the comparisons whose box sets
disagree are listed, worst first, with the clean comparisons
counted beside them, so the largest box disagreements get reviewed
before the small ones. The queue downloads as CSV in the same
order, and **Printable review** shows it as a clean page for paper
or PDF; without a threshold the screen asks and the CSV and the
printable page refuse.

To file the whole batch picture, the lead opens **Printable batch
summary**: identity, progress, finals per label and per-labeler
counts on one clean page with no controls, printed or saved as PDF
and signed by hand, or downloaded as one CSV with the same numbers.

These numbers are counts from this batch, shown with their denominators.
The program does not turn them into a grade, a ranking score, or a pay
decision; that judgment is the QA lead's.

## Step 6 — Send weak work back

- Using the quality bar they set (or their own judgment from step 5), the
  QA lead sends a labeler's weak tasks back for rework, with a note saying
  what to fix. The original answers stay on record; rework is a new
  answer, not an edit that erases the mistake.
- Sent-back tasks return to that labeler's queue. When reworked, they
  re-enter agreement and adjudication like any other answer, and the QA
  lead can see before/after.
- A batch cannot be delivered while sent-back tasks are still open, unless
  the QA lead explicitly excludes them and that exclusion is written into
  the quality report.
- The **Printable rework queue sheet** prints the queue for paper/PDF:
  standing/open/done/withdrawn counts, done share, open by assignee,
  open tasks named, and every entry with withdrawn named, and no forms.

## Step 7 — Deliver the final batch with a quality report

Outputs, as files the QA lead can hand to whoever asked for the data:

| Output file | Contents |
|---|---|
| Final batch (Label Studio JSON) | Every delivered task with its final label as an annotation, in the same export shape it could have arrived in — https://labelstud.io/guide/export.html |
| Final batch (COCO JSON), for image work | `images`, `annotations` with `bbox` `[x, y, width, height]`, `categories` — https://cocodataset.org/dataset/format-data.htm |
| Final batch (CSV) | One row per task: id, text/image reference, final label, provenance (agreed/adjudicated), adjudication reason where there is one |
| Quality report | Batch name and dates; tasks imported/delivered/excluded and why; overlap size; raw agreement; pairwise Cohen's kappa; Krippendorff's alpha (nominal); disagreements found and how each was adjudicated (with reasons); per-labeler counts and confusion lists; work sent back and its outcome |

Rules for delivery:

- A task with no final label is not silently dropped: it is either
  delivered without a label and listed as such, or excluded and listed as
  excluded, with the reason. The counts in the report add up to the counts
  that were imported.
- The quality report shows counts next to every rate, and names the
  measures it used with their sources, so the person receiving the data
  can check what "agreement" meant.
- Exporting twice gives the same files for the same batch state; the
  report carries the date it was generated.
- The **Printable quality gate sheet** prints the batch's delivery
  verdict for paper/PDF: standing/pass/fail/undefined/withdrawn
  counts and every gate with its threshold, observed percent with
  counts, and verdict, withdrawn named, and no forms.

## Step 8 — Hours, pay, and the accountant statement

- At the end of the period the QA lead opens **Hours and pay** and
  declares the pay period, the currency name, and the decimal places
  pay is rounded to. None is preselected: a blank is refused by name.
- For each labeler they enter the hours worked and the hourly rate
  they agreed. Pay per line is hours x rate, rounded half-up to the
  declared places; the total is the sum of the rounded lines.
- A wrong entry is corrected with a reason (history keeps old and
  new) or cancelled and restored from the screen; a second active
  entry for the same labeler in one statement is refused by name.
- The accountant statement CSV carries period, currency, places,
  one row per active entry, and the total the lines add to.
- **Printable statement** gives the same lines and total as a
  clean page for paper or PDF, with blank signature lines and no
  editing forms; a cancelled statement refuses printing until
  restored.

## Step 9 — Review turnaround

- The QA lead opens **Review turnaround** on the batch and declares
  the target in days with its basis, who decided it, and its
  effective date. No target is preselected or invented.
- Each review packet is recorded pending or reviewed with its ready
  date, reviewed date, and reviewer. Pending and over-target
  packets are named; the share within target is undefined, never 0,
  until a target stands and something has been reviewed.
- A wrong packet or target is corrected, withdrawn, or restored
  from the screen with a reason; the CSV carries every verdict.

## Step 10 — Span review queue

- The QA lead opens **Span review queue** on the batch. Only tasks
  whose span sets differ between labelers are listed; identical
  sets need no review.
- Each differing task is assigned to a named reviewer with the
  assigned date and what to check. Nothing is preselected and no
  deadline is invented.
- An entry is open or done; done carries the date, who did it, and
  a note. The done share is undefined, never 0, until something
  stands. Entries can be corrected, withdrawn, and restored from
  the screen with a reason; the CSV carries every entry.
- The **Printable span review sheet** prints the same queue for
  paper/PDF: candidates, counts, done share, open by reviewer, and
  every entry with withdrawn named, and no forms.

## Step 11 — Delivery note to hand over

- After delivering, the QA lead opens **Delivery note (print)** on
  the batch and prints one note per delivery version: status, who
  delivered and when, the recorded note, and every frozen file with
  its delivered/excluded counts and full SHA-256.
- The lead and the client sign the delivered-by / received-by lines
  on paper. A superseded or withdrawn version stays named as such,
  and the CSV download carries the same note, one row per file.

## Step 12 — Training sheet to file

- After a training session, the QA lead opens **Printable training
  sheet** on the session and prints the before/after counts, the
  lead-set bar and whether it was met, and every exercise with the
  original and blind re-label answers.
- The sheet never shows the adjudicated answer or its reason, so
  filing or handing it over cannot break the blind re-label; the
  CSV download carries the same numbers, one row per exercise.

## What the day must survive (ordinary mess)

The fixtures in `fixtures/` exercise, and the day must handle without
losing data or lying about it:

- Arabic and English text in the same batch, including right-to-left text.
- Dates in two formats (e.g. `2026-12-29` and `29/12/2026`).
- A record with a missing field, a duplicated task, an unknown label.
- A cancelled annotation (`was_cancelled: true`).
- A labeler who disagrees a lot on one label pair, so steps 3–6 have real
  work to do.
- An import file that is empty or entirely invalid: reported as such, with
  every error, and no "success".

Sources: the verified references are collected in
[sources.md](sources.md).
