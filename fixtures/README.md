# Labelward fixtures

Ordinary files of the shapes a QA lead actually receives, plus dirty
versions whose every error is listed below. Import must report **all**
errors at once, each with its line number (CSV) or record number (JSON,
counting from 1 in file order), import the valid records, and never say
"success" when nothing was imported.

Label set for the text fixtures: `positive`, `negative`, `neutral`.
Labeler IDs in the Label Studio files are `completed_by` user IDs, as in a
real export (names are not in the file — see `docs/sources.md`):
**11 = Sara**, **12 = Omar**. On import, the QA lead names
these IDs.

Dates appear in two formats on purpose: `2026-12-20` and `20/12/2026`
(day first). Text is Arabic and English in the same files.

## Clean set

### `clean/label-studio-export.json`

12 tasks (ids 1–12), customer-support messages, Arabic and English.
23 annotations: 22 real labels plus 1 cancelled.

- Tasks 1–10: labeled by both Sara (11) and Omar (12) — the
  double-labeled subset. They agree on 6, disagree on 4 (tasks 5, 6, 7, 8).
- Task 11: labeled by Sara only (`positive`).
- Task 12: labeled by Omar (`negative`); Sara's annotation is
  `was_cancelled: true` with an empty `result`. It must be recorded as
  cancelled and counted nowhere as a label.
- Omar's disagreements are all `neutral` where the adjudicated answer is
  not (tasks 5, 6, 7); Sara's one disagreement is task 8. This is what
  the per-labeler profile and send-back steps exercise.
- Expected numbers: raw agreement
  6/10, Cohen's kappa 7/17 ≈ 0.4118, Krippendorff's alpha (nominal)
  3/7 ≈ 0.4286.

### `clean/coco.json`

3 images, 3 categories (`person`, `car`, `bicycle`), 5 annotations.
`bbox` is `[x, y, width, height]` in pixels from the top-left corner;
`area` equals width × height for every box. One image file name is
written in Arabic script (the Arabic word for "street" followed by
`-002.jpg`) and `date_captured` uses both date formats.
`segmentation` is an empty list, as in Label Studio's COCO export example
(see the flag in `docs/sources.md`).

### `clean/tasks.csv`

6 tasks (`C-01`–`C-06`), Arabic and English, both date formats, one text
field containing a quoted comma. Columns:
`task_id,text,received_date,existing_label,labeler_id`.
Two rows arrive with an existing label and labeler (`C-01` positive by 11,
`C-04` positive by 12); the other four are unlabeled.

## Dirty set — every error, by record/line

### `dirty/label-studio-dirty.json` (10 records; 2 valid, 8 errors)

| Record | Error |
|---|---|
| 1 | — valid (task 101, `positive` by 11) |
| 2 | duplicate task id 101 (already seen at record 1) |
| 3 | missing `data.text` |
| 4 | unknown label `angry` (not in the label set) |
| 5 | annotation missing `completed_by` |
| 6 | task missing `id` |
| 7 | `choices` is empty but `was_cancelled` is false — no label chosen |
| 8 | `data.text` is an empty string |
| 9 | `completed_by` is the string `"eleven"`, not a user ID number |
| 10 | — valid (task 108, `positive` by 12) |

Expected import report: 10 records read, 2 imported, 8 rejected, all 8
errors listed with record numbers in one report.

### `dirty/tasks-dirty.csv` (header + 8 rows; 2 valid, 6 errors)

Line numbers count the header as line 1.

| Line | Error |
|---|---|
| 2 | — valid (`C-101`) |
| 3 | duplicate task id `C-101` (already seen at line 2) |
| 4 | missing `text` |
| 5 | unknown label `angry` |
| 6 | unreadable date `2026-13-40` |
| 7 | missing `task_id` |
| 8 | extra field: 6 fields where the header has 5 |
| 9 | — valid (`C-109`) |

Expected import report: 8 rows read, 2 imported, 6 rejected, all 6 errors
listed with line numbers in one report.

### `dirty/coco-dirty.json` (4 image records, 7 annotation records)

Images (record = position in `images`):

| Record | Error |
|---|---|
| 1 | — valid (image 1) |
| 2 | duplicate image id 1 |
| 3 | missing `file_name` (image 2) |
| 4 | — valid (image 3) |

Annotations (record = position in `annotations`):

| Record | Error |
|---|---|
| 1 | — valid (person box on image 1) |
| 2 | `image_id` 99 matches no image |
| 3 | `category_id` 77 matches no category |
| 4 | `bbox` width is negative (`[10, 10, -5, 20]`) |
| 5 | `bbox` has 3 numbers, not 4 (`[10, 10, 20]`) |
| 6 | box runs past the image edge: x 630 + width 50 > image width 640 |
| 7 | missing `bbox` |

Expected import report: all 8 errors (2 image + 6 annotation) listed with
record numbers in one report; the valid image and annotation records are
imported and counted as such.

### `dirty/empty.json`, `dirty/empty.csv`, `dirty/broken.json`

- `empty.json`: `[]` — zero records. The report must say nothing was
  imported; it must not say "success".
- `empty.csv`: header only, zero rows. Same rule.
- `broken.json`: truncated mid-file, not valid JSON. The report must say
  the file could not be read as JSON (with the parser's line/column if
  available) and that nothing was imported.
