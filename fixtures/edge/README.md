# Labelward edge fixtures

Ordinary-but-tricky batches that sit next to the clean and dirty sets in
`fixtures/README.md`. Each file below is a Label Studio JSON export in the
same shape as `fixtures/clean/label-studio-export.json`
(`docs/sources.md` §1): tasks with `data.text`, `annotations` carrying
`completed_by` user IDs and `result[].value.choices`, Arabic and English
text, and dates in both `2026-12-20` and `20/12/2026` (day first) formats.

For every file, the QA lead's choices at import are the same as the clean
run unless stated otherwise: label set `positive`, `negative`, `neutral`;
`completed_by` 11 = سارة (Sara), 12 = عمر (Omar); the label results use
`from_name` = `sentiment`. No quality bar or agreement threshold is set in
any of these scenarios, and none may be invented by the program
(`docs/sources.md` §3, §4, §6: interpretation bands and alpha cut-offs are
unverified here and are the QA lead's judgment, never a hard-coded
pass/fail).

## `all-agree-single-label.json` — everyone agrees, on one label only

4 tasks (ids 201–204), each labeled by both Sara (11) and Omar (12), and
every one of the 8 labels is `positive`.

Expected behavior:

- Import: **4 records read, 4 imported, 0 rejected**; 8 labels, 0 cancelled.
- Raw agreement: **4/4 = 1.0000**, shown as count and rate.
- Cohen's kappa (Sara vs Omar): **undefined**. Both labelers used a single
  identical label for everything, so the chance-agreement term p_e = 1 and
  kappa is 0/0. The program says so with the counts; it does not print 1.0
  or 0.0 as if measured (`docs/sources.md` §3).
- Krippendorff's alpha (nominal): **undefined**. All pairable ratings are
  the same value, so alpha is 0/0; the program reports "undefined" with the
  counts rather than picking a side between the sources that disagree
  (`docs/sources.md` §4).
- Disagreement list: **empty** — and that emptiness is shown next to the
  4/4 agreement count, not as a kappa or alpha of 1.
- Final labels: `positive` ×4, provenance **agreed** on all 4; no
  adjudication is needed or offered as required work.
- Per-labeler profile: Sara and Omar each match the final label **4/4**,
  with empty confusion lists. No send-back is suggested by any threshold.

Why this file exists: perfect raw agreement on a single label is exactly
where kappa and alpha stop being defined. A program that prints κ = 1.0000
or α = 1.0000 here is inventing a number the sources do not support.

## `single-labeler.json` — only one labeler in the whole batch

4 tasks (ids 301–304), each labeled by Sara (11) only:
`positive`, `negative`, `neutral`, `positive`. Omar (12) does not appear in
the file.

Expected behavior:

- Import: **4 records read, 4 imported, 0 rejected**; 4 labels, 0 cancelled.
  The program asks the QA lead to name ID 11 and does not invent a second
  labeler or a name for an ID that is not in the file
  (`docs/sources.md` §1).
- Agreement: **not measurable** — no task has two ratings, so there is no
  raw agreement rate, no pairwise kappa (no pair of labelers shares a
  finished task), and Krippendorff's alpha is **undefined** (a unit with a
  single rating contributes nothing; with no pairable unit alpha is 0/0 —
  `docs/sources.md` §4). The view says "no agreement measurable yet" with
  the counts (4 single-labeled tasks, 0 double-labeled); it does not show
  0%, 100%, κ = 0, α = 0, or a blank that looks like a number
  (`docs/user-day.md` Step 3).
- Disagreement list: **empty because nothing was double-labeled**, and it
  must not be presented as evidence that labelers agree.
- Per-labeler profile: Sara labeled **4**, cancelled **0**; label counts
  positive ×2, negative ×1, neutral ×1. There is no match-against-final
  rate until final labels exist, and no confusion list is fabricated.
- Delivery: the 4 tasks have no final label until the QA lead either
  accepts the single labels as final (provenance **single-labeled**, final
  counts positive ×2, negative ×1, neutral ×1) or excludes / delivers them
  unlabeled, listed as such. They are never silently dropped and never
  marked "agreed" (`docs/user-day.md` Steps 4 and 7).

## `label-outside-set.json` — labels that are not in the chosen set

4 records (task ids 401–404). The QA lead has chosen the label set
`positive`, `negative`, `neutral` for this batch. Two records use labels
outside that set:

| Record | Task | Labeler | Label | Expected |
|---|---|---|---|---|
| 1 | 401 | 11 | `positive` | valid |
| 2 | 402 | 12 | `angry` | **error: unknown label `angry`** |
| 3 | 403 | 11 | `negative` | valid |
| 4 | 404 | 12 | `urgent` | **error: unknown label `urgent`** |

Expected behavior:

- Import report, all at once: **4 records read, 2 imported, 2 rejected**,
  with both errors listed by record number (records 2 and 4) in one report
  — not one error at a time, and not a bare "success"
  (`docs/user-day.md` Step 1; `fixtures/README.md`).
- `angry` and `urgent` are **not** added to the label set, not mapped to a
  label inside the set (e.g. `angry` → `negative`), and not stored as
  labels. A label that is not in the set is an import error, not a silent
  new label (`docs/user-day.md`, "Before the day starts").
- The 2 valid tasks (401 `positive` by Sara, 403 `negative` by Sara) are
  imported and usable; the rejected records do not take them down.
- If the program asks about the label set only after reading the file, the
  QA lead still chooses `positive`, `negative`, `neutral`; a program that
  pre-fills the set with every label found in the file, so the errors
  disappear, is hiding the mistake this fixture exists to catch.

## `unannotated-batch.json` — a batch with no labels yet

3 tasks (ids 501–503), Arabic and English, with empty `annotations` and
empty `predictions` on every task. This is the shape of a batch handed over
before anyone has labeled it.

Expected behavior:

- Import: **3 records read, 3 imported, 0 rejected**; 0 labels, 0
  cancelled. Importing tasks with no annotations is a normal import, not an
  error and not "nothing imported" (`docs/sources.md` §1: an export may
  legitimately contain only annotated tasks, and the converse — tasks
  awaiting labels — is the assignment step's input).
- Agreement: **not measurable yet**, with counts (3 tasks, 0 labeled,
  0 double-labeled). No rate, kappa, or alpha is shown as a number
  (`docs/user-day.md` Step 3).
- Assignment is where the day continues: the QA lead names the labelers and
  chooses the overlap; how much is double-labeled is their choice, not a
  program default (`docs/sources.md` §6). Until both labelers finish a
  shared task, the agreement view keeps saying so plainly.
- Delivery before any labeling: all 3 tasks are listed as unlabeled or
  excluded with a reason; none is silently dropped, and the delivered +
  excluded + unlabeled counts add up to the 3 imported
  (`docs/user-day.md` Step 7).
