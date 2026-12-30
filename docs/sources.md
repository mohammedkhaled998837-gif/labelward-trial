# Labelward — sources

This page explains the source behind every format and measure the
program uses, and what stays the QA lead's own choice.

Every format and every measure the program uses, with the exact source it was
verified from. Verified 2026-12-29. Items marked **unverified** must not be
hard-coded as rules; where a rule has no source, the QA lead decides it in
the program, by name.

## Contents

1. [Label Studio JSON export](#1-label-studio-json-export-import-and-export)
2. [COCO JSON](#2-coco-json-import-and-export-image-work)
3. [Cohen's kappa](#3-cohens-kappa-pairwise-agreement-two-labelers)
4. [Krippendorff's alpha](#4-krippendorffs-alpha-nominal-all-labelers-at-once)
5. [F1 and macro F1](#5-f1-and-macro-f1-per-label-precisionrecall-balance)
6. [CSV task lists](#6-csv-task-lists)
7. [What has no source](#7-what-has-no-source-and-is-therefore-the-qa-leads-choice)

Back to the [README](../README.md) and the
[QA lead's day](user-day.md).

## 1. Label Studio JSON export (import and export)

Official documentation:

- Export annotations: https://labelstud.io/guide/export.html
- Task format: https://labelstud.io/guide/task_format.html

What the official pages state, and what Labelward relies on:

- The JSON export is a list of tasks. Each task has `id`, `created_at`,
  `updated_at`, `project`, `data` (the task content as imported, e.g.
  `{"text": ...}` or `{"image": ...}`), `annotations`, and `predictions`.
- `annotations` is an array of the labeling results for the task. Each
  annotation has `id`, `result` (array), `was_cancelled`, `ground_truth`,
  `created_at`, `updated_at`, `lead_time` (seconds), `result_count`,
  `task`, and `completed_by`.
- `annotations.completed_by` is the **user ID** (a number) of the user who
  created the annotation. Names are not in the export; the docs say the ID
  matches the list order of users on the People page. Consequence for
  Labelward: on import the QA lead names each `completed_by` ID; the
  program must not invent a name for an ID.
- `annotations.was_cancelled` is a boolean: whether the annotation was
  skipped or cancelled. Cancelled annotated tasks **are included** in the
  export. Consequence: a cancelled annotation is recorded as cancelled and
  never counted as a label, in agreement or anywhere else.
- Each item of `result` has `id` (string, characters `A-Za-z0-9_-`),
  `from_name` (name of the control tag), `to_name` (name of the object
  tag), `type` (type of tag), and `value`, whose structure depends on the
  tag. For a classification (`Choices`) result the shape is
  `{"from_name": ..., "to_name": ..., "type": "choices",
  "value": {"choices": ["positive"]}}` — the `type: "choices"` /
  `value.choices` shape is shown in Label Studio's own template
  documentation, e.g. https://labelstud.io/templates/interfaces-multi-turn.html
  **Partially verified:** the export/task-format pages above describe
  `result.value` only as tag-specific; the concrete `choices` shape was
  confirmed from the template pages, not from a single canonical schema
  page. Import must therefore also accept being told which `from_name`
  holds the label, instead of assuming one fixed name.
- Image annotations in Label Studio JSON use **percentages** of the image
  size for `x, y, width, height`, not pixels, with conversion
  `pixel_x = x / 100 * original_width` (and likewise for y/width/height).
  This is the opposite convention from COCO (pixels, section 2); mixing
  them up silently corrupts boxes, so the unit travels with the data.
- `predictions` and `drafts` follow a similar shape to `annotations` but
  are model predictions / drafts, not human labels. Labelward does not
  count them as labeler work; if present, the import report says they were
  seen and set aside.
- Open-source Label Studio exports annotated tasks only by default;
  unannotated tasks need `download_all_tasks=true`. Consequence: an import
  file may legitimately contain only annotated tasks, and the absence of a
  task from the file proves nothing.

## 2. COCO JSON (import and export, image work)

Official documentation: https://cocodataset.org/dataset/format-data.htm

What the official page states, and what Labelward relies on:

- Annotations are stored as JSON. All annotation types share the basic
  structure: `info`, `images` (array), `annotations` (array), `licenses`
  (array); object detection adds `categories`.
- `image`: `id` (int), `width` (int), `height` (int), `file_name` (str),
  `license` (int), `flickr_url`, `coco_url`, `date_captured`.
- Object-detection `annotation`: `id` (int), `image_id` (int),
  `category_id` (int), `segmentation` (RLE or list of polygons), `area`
  (float), `bbox`: **`[x, y, width, height]`**, `iscrowd` (0 or 1).
- Box coordinates are measured from the **top-left** image corner and are
  **0-indexed**. `bbox` is top-left plus width/height — it is not
  `[x_min, y_min, x_max, y_max]`.
- `categories` stores the mapping of category id to category and
  supercategory names: each entry is `{"id": int, "name": str,
  "supercategory": str}`. The label set for a COCO batch is therefore the
  categories in the file, by id; a `category_id` with no matching category
  is an import error, not a new label.
- `iscrowd = 0`: single object, polygon segmentation. `iscrowd = 1`:
  a collection of objects, RLE segmentation.
- To match an annotation to its image, use `annotation.image_id ==
  image.id`. An `image_id` with no matching image is an import error.

Notes and limits:

- The official page does not state that `segmentation` may be an empty
  list. Label Studio's own COCO export example shows `"segmentation": []`
  (https://labelstud.io/guide/export.html), so Labelward accepts an empty
  list on import and writes it back, but does not claim the COCO page
  sanctions it. **Flagged, not invented.**
- COCO has no field for who annotated a box. A COCO file therefore arrives
  as one set of boxes with no labeler identity; double-labeling and
  agreement for image work happen inside Labelward, not from the file.
- Whether two boxes from two labelers count as "the same box" (an overlap
  / IoU threshold) has **no source in the COCO format page** and no single
  canonical value. **Unverified as a rule:** the QA lead sets it by name,
  or the program shows boxes side by side without claiming a match.
  The box-agreement screen therefore asks the lead for the threshold
  and has no default; IoU itself is intersection area over union area
  of the two `[x, y, width, height]` boxes.
- Beside IoU, matched pairs show the Dice coefficient: twice the
  intersection area over the sum of the two box areas. Source: Dice,
  L. R. (1945). "Measures of the Amount of Ecologic Association
  Between Species." *Ecology*, 26(3), 297-302. No good/bad band for
  Dice or IoU is sourced, so none is shown; with no matched boxes the
  mean Dice is undefined, never 0.

The median IoU beside the mean on the Box agreement page is the
middle matched-pair IoU, or the mean of the two middle values for an
even pair count (NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location). It is shown on the screen, the
printable page, and in every CSV row as `median_iou`; with no matched
pair it is undefined, never 0, and no good/bad band is applied.

## 3. Cohen's kappa (pairwise agreement, two labelers)

Original reference:

- Cohen, J. (1960). "A coefficient of agreement for nominal scales."
  *Educational and Psychological Measurement*, 20(1), 37–46.
  DOI: https://doi.org/10.1177/001316446002000104
  (Citation and abstract verified via APA PsycNet:
  https://psycnet.apa.org/record/1960-06759-001 — the abstract gives
  κ = (P_o − P_c) / (1 − P_c), "the proportion of joint judgments in which
  there is agreement, after chance agreement is excluded", with upper
  limit +1.00. The full text is paywalled and was **not** read; nothing
  below depends on unread pages.)

Definition used:

- κ = (p_o − p_e) / (1 − p_e), where p_o is the observed proportion of
  agreement and p_e is the agreement expected by chance, estimated from
  each labeler's own marginal label frequencies:
  p_e = Σ_c (share of label c by labeler A) × (share of label c by
  labeler B).
- This definition, including "p_e is estimated using a per-annotator
  empirical prior over the class labels", is stated in the scikit-learn
  documentation, which cites Cohen (1960):
  https://scikit-learn.org/1.7/modules/generated/sklearn.metrics.cohen_kappa_score.html
- Kappa is for exactly two labelers and nominal (unordered) categories,
  computed over tasks both labelers finished. It is 1 at perfect
  agreement, 0 at chance-level agreement, and can be negative.
- If p_e = 1 (both labelers used a single identical label for everything),
  kappa is undefined (0/0). The program must say so with the counts, not
  print 1.0 or 0.0 as if measured.

Published worked example (the calculation check):

From the scikit-learn documentation above:

- y1 = ["negative", "positive", "negative", "neutral", "positive"]
- y2 = ["negative", "positive", "negative", "neutral", "negative"]
- Expected κ = **0.6875**.

Brennan-Prediger coefficient, shown beside kappa and Scott's pi in
the pair matrix:

- Brennan, R. L., & Prediger, D. J. (1981). "Coefficient kappa: Some
  uses, misuses, and alternatives." *Educational and Psychological
  Measurement*, 41(3), 687–699.
  DOI: https://doi.org/10.1177/001316448104100307
- BP = (p_o − 1/q) / (1 − 1/q), where q is the number of possible
  categories — here the batch label set, including labels nobody
  used yet — so chance agreement is fixed at 1/q instead of
  estimated from the marginals. For q = 2 this is 2·p_o − 1.
- Undefined, never 0 or 1, with no compared pairs or q < 2.

Gwet's AC1, shown beside kappa, Scott's pi and Brennan-Prediger in
the pair matrix:

- Gwet, K. L. (2008). "Computing inter-rater reliability and its
  variance in the presence of high agreement." *British Journal of
  Mathematical and Statistical Psychology*, 61(1), 29–48.
  DOI: https://doi.org/10.1348/000711006X126600
- AC1 = (p_o − p_e) / (1 − p_e) with
  p_e = Σ π_k(1−π_k)/(q−1), π_k the pooled share of category k over
  both labelers and q the batch label set including unused labels.
  p_e ≤ 1/q, so it shrinks when one category dominates instead of
  inflating kappa's chance term.
- Undefined, never 0 or 1, with no compared pairs or q < 2; every
  pair agreeing on one label with q ≥ 2 is a real 1.0 (p_e = 0).

Median raw agreement, shown beside the pair matrix rows:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each compared pair's agreed/compared, exact
  fractions, each pair weighted equally however many tasks it
  compared. Pairs that never compared stay out; with no
  compared pair the median is undefined, never zero.

Interpretation bands (e.g. Landis & Koch's labels) are **not** used:
**unverified** here against their original paper, and a band label is a
judgment the QA lead makes with the counts in front of them.

## 4. Krippendorff's alpha, nominal (all labelers at once)

Original reference:

- Krippendorff, K. (2011). "Computing Krippendorff's Alpha-Reliability."
  Annenberg School for Communication, University of Pennsylvania.
  https://repository.upenn.edu/asc_papers/43
  (Repository record verified: title, abstract, publication date
  2011-01-25, postprint. The alpha definition, coincidence-matrix
  construction, and worked example below were verified against the
  statsmodels documentation, which follows and cites Krippendorff (2011):
  https://www.statsmodels.org/dev/generated/statsmodels.stats.inter_rater.krippendorff_alpha.html)

Definition used (nominal level only):

- α = 1 − D_o / D_e: observed disagreement over disagreement expected by
  chance. Equivalently, with the coincidence matrix `o_ck`, margins
  `n_c = Σ_k o_ck`, and `n = Σ_c n_c`:
  α = 1 − (n − 1) · Σ_c Σ_k o_ck δ²_ck / Σ_c Σ_k n_c n_k δ²_ck,
  where for nominal data δ²_ck = 0 if c = k and 1 otherwise.
- Coincidence matrix: only units (tasks) with at least two ratings are
  used. Within a unit with m ratings, each of the m(m−1) ordered pairs of
  ratings adds 1/(m−1) to the cell of its two values. A unit with a single
  rating contributes nothing; missing ratings are simply absent, which is
  why alpha handles partial overlap and more than two labelers.
- Alpha is 1 for perfect agreement and 0 for chance-level agreement. If no
  task has two or more ratings, or all pairable ratings are the same
  value, alpha is 0/0 — undefined. (statsmodels returns `nan` in that
  case; R's `irr::kripp.alpha` returns 1 when all ratings are equal. The
  sources disagree, so Labelward reports "undefined" with the counts and
  does not pick a side silently.)

Published worked example (the calculation check):

Krippendorff's (2011) example, as reproduced in the statsmodels
documentation above: 12 units rated by 4 coders, 7 missing ratings.
Rows are units, columns are coders, `·` is missing:

| Unit | Coder 1 | Coder 2 | Coder 3 | Coder 4 |
|---|---|---|---|---|
| 1 | 1 | 1 | · | 1 |
| 2 | 2 | 2 | 3 | 2 |
| 3 | 3 | 3 | 3 | 3 |
| 4 | 3 | 3 | 3 | 3 |
| 5 | 2 | 2 | 2 | 2 |
| 6 | 1 | 2 | 3 | 4 |
| 7 | 4 | 4 | 4 | 4 |
| 8 | 1 | 1 | 2 | 1 |
| 9 | 2 | 2 | 2 | 2 |
| 10 | · | 5 | 5 | 5 |
| 11 | · | · | 1 | 1 |
| 12 | · | 3 | · | · |

Expected values published for this matrix:

- Nominal α = **0.743** (statsmodels documentation; exactly
  904/1216 ≈ 0.74342).
- Interval α = **0.849** (statsmodels documentation). Labelward computes
  nominal only; the interval value is recorded so nobody mistakes the
  nominal number for a different level of measurement.
- Ordinal α = 0.815 and ratio α = 0.797 are reported by secondary
  calculators reproducing the same example; they were **not** verified
  against the 2011 guide itself and are not used. **Flagged unverified.**

Quality thresholds for alpha (commonly quoted cut-offs such as 0.800 /
0.667) were **not** verified against Krippendorff's published text in this
pass. **Unverified:** the program must not hard-code them as pass/fail
rules. The QA lead sets their own bar, by name, with the counts visible.

## 5. F1 and macro F1 (per-label precision/recall balance)

F1 for a label is the harmonic mean of its precision and recall,
F1 = 2PR/(P+R), as defined by scikit-learn's
`f1_score` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html),
computed in count form 2TP/(2TP+FP+FN). Macro F1 here is the
unweighted mean of the per-label F1 values that are defined, with
the number of labels averaged shown beside it. A one-sided
label (never predicted with support, or predicted with no support) has
F1 0 and stays in the mean; F1 is undefined (never 0) and left out
only when predicted and support are both 0. No pass/fail band is sourced, so
none is applied.

Weighted F1 per labeler weights each label's F1 by its
support (final count), as in scikit-learn's `f1_score` with
`average='weighted'` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html):
sum(support_k * F1_k) / sum(support_k), shown beside macro F1. A
label with no support carries weight 0. Undefined (never 0) when
nothing is compared; no pass/fail band is sourced, so none is
applied.

Median F1 per labeler is the middle defined per-label F1 value,
or the mean of the two middle values for an even count, after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of
Location (https://www.itl.nist.gov/div898/handbook/prc/section1/prc151.htm),
shown beside macro and weighted F1 with the defined-label count.
A one-sided label's real F1 0 stays in the median; a label with
undefined F1 is left out. Undefined (never 0) when no per-label
F1 is defined; no pass/fail band is sourced, so none is applied.
`median_f1` and `median_f1_labels` ride on every confusion CSV
row.

F0.5 and F2 per label are the F-beta scores at beta 0.5 and 2,
as in scikit-learn's
`fbeta_score` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fbeta_score.html): (1+beta^2)TP/((1+beta^2)TP+FP+beta^2
FN), shown beside F1.
Beta below 1 weights precision more, beta above 1 weights
recall more. Macro F0.5 and macro F2 are the unweighted means
of the defined per-label values, with the number of labels
averaged shown beside them. A one-sided label scores 0 and
stays in the mean; undefined (never 0) and left out only when
predicted and support are both 0. No pass/fail band is sourced,
so none is applied.

Matthews correlation coefficient (MCC) per labeler uses the
multiclass form of Gorodkin (2004), as in scikit-learn's
`matthews_corrcoef` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.matthews_corrcoef.html): (c*s
- sum p_k t_k) / sqrt((s^2 - sum p_k^2)(s^2 - sum t_k^2)), with
s compared, c correct, p_k predicted counts and t_k final counts.
Undefined (never 0 or 1) when nothing is compared or the denominator
is 0; no pass/fail band is sourced, so none is applied.

Jaccard index per label is the plain overlap TP/(TP+FP+FN)
between what the labeler predicted as the label and what finally
carries it, as in scikit-learn's
`jaccard_score` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.jaccard_score.html),
shown beside F1, which double-counts true positives. Macro
Jaccard is the unweighted mean of the defined per-label values,
with the number of labels averaged shown beside it. A one-sided
label has Jaccard 0 and stays in the mean; Jaccard is
undefined (never 0) and left out only when predicted and support are both
0, and macro Jaccard is undefined when no label is defined. No
pass/fail band is sourced, so none is applied.

The same plain overlap is shown for text spans: exact-span Jaccard
per labeler pair is exact/(spans A + spans B - exact) beside the
exact rate; identical span sets give 1, no exact match gives a real
0, and it is undefined only when neither side carries a span.

Fowlkes-Mallows index per label is the geometric mean of
precision and recall, TP/sqrt((TP+FP)(TP+FN)) (Fowlkes &
Mallows 1983), as in scikit-learn's
`fowlkes_mallows_score` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fowlkes_mallows_score.html),
shown beside Jaccard. Macro Fowlkes-Mallows is the unweighted
mean of the defined per-label values, with the number of labels
averaged shown beside it. A one-sided label has Fowlkes-Mallows
0 and stays in the mean; it is undefined (never 0) and left out
only when predicted and support are both 0, and macro
Fowlkes-Mallows is undefined when no label is defined. No
pass/fail band is sourced, so none is applied.

Specificity per label is TN/(TN+FP), true negatives over every
task whose final label is not that label, as defined by Altman &
Bland (BMJ 1994, https://doi.org/10.1136/bmj.308.6943.1552),
shown beside recall. Macro specificity is the unweighted mean
of the defined per-label values, with the number of labels
averaged shown beside it. It is undefined (never 0) and left
out when the label was neither predicted nor in any final, or
when it has no final negatives (TN+FP=0), and macro specificity
is undefined when no label is defined. Weighted specificity
weights each supported label's specificity by its support, shown
beside macro specificity with the number of supported labels
beside it; a supported label with undefined specificity makes it
undefined rather than scoring that label 0. No pass/fail band is sourced, so none is applied.

Negative predictive value per label is TN/(TN+FN), true
negatives over every task not predicted as that label, as
defined by Altman & Bland (BMJ 1994,
https://doi.org/10.1136/bmj.309.6947.102), shown beside
specificity; precision is the positive predictive value, this
its pair for negative predictions. Macro negative predictive
value is the unweighted mean of the defined per-label values,
with the number of labels averaged shown beside it. It is
undefined (never 0) and left out when the label was neither
predicted nor in any final, or when nothing was predicted away
from it (TN+FN=0), and macro negative predictive value is
undefined when no label is defined. Weighted negative predictive
value weights each supported label's value by its support, shown
beside macro with the number of supported labels beside it; a
supported label with undefined value makes it undefined rather
than scoring that label 0. No pass/fail band is sourced, so
none is applied.

Youden's J per label is recall + specificity - 1, as defined by
Youden (1950), "Index for rating diagnostic tests", Cancer 3(1),
32-35 (https://doi.org/10.1002/1097-0142(1950)3:1<32::AID-CNCR2820030106>3.0.CO;2-3),
shown beside specificity. Macro Youden's J is the unweighted
mean of the defined per-label values, with the number of labels
averaged shown beside it. It is undefined (never 0) and left out
when recall or specificity is undefined, and macro Youden's J is
undefined when no label is defined. Weighted Youden's J weights
each supported label's value by its support, shown beside macro
with the number of supported labels beside it; a supported label
with undefined value makes it undefined rather than scoring that
label 0. No pass/fail band is
sourced, so none is applied.

Markedness per label is precision + negative predictive
value - 1, as defined by Powers (2011), "Evaluation: From
Precision, Recall and F-Measure to ROC, Informedness,
Markedness & Correlation", Journal of Machine Learning
Technologies 2(1), 37-63, shown beside Youden's J, its
dual (informedness combines recall and specificity; markedness
combines precision and negative predictive value). Macro
markedness is the unweighted mean of the defined per-label
values, with the number of labels averaged shown beside it.
Weighted markedness weights each supported label's value by
its support (final count), the prevalence view beside macro,
with the supported label count; a supported label with
undefined markedness makes it undefined, never a silent 0.
It is undefined (never 0) and left out when precision or
negative predictive value is undefined, and macro markedness
is undefined when no label is defined. No pass/fail band is
sourced, so none is applied.

Macro precision is the unweighted mean of the defined per-label
precision values, as in scikit-learn precision_score with
average='macro' (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html),
shown beside balanced accuracy (macro recall) with the number of
labels averaged beside it. A label never predicted has undefined
precision and is left out, never scored 0; a label predicted but
never final scores a real 0 and stays in the mean. Macro
precision is undefined when no label was predicted. No pass/fail
band is sourced, so none is applied.

Weighted precision weights each per-label precision by its
support, as in scikit-learn precision_score with
average='weighted' (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html),
shown beside macro precision with the number of supported
labels beside it. A supported label that is never predicted
has undefined precision, so weighted precision is undefined
rather than scoring that label 0; no pass/fail band is sourced,
so none is applied.

Prevalence per label is support/compared, the share of finals
carrying the label, and label bias per label is
predicted/compared, the share of the labeler's answers carrying
it, as defined by Powers (2011), "Evaluation: From Precision,
Recall and F-Measure to ROC, Informedness, Markedness &
Correlation", Journal of Machine Learning Technologies 2(1),
37-63 (RP/N and PP/N), shown beside markedness with bias minus
prevalence beside them. A label in neither marginal is a real
0; both are undefined (never 0) only when nothing is compared.
There is no macro value, since the shares sum to 1. No
pass/fail band is sourced, so none is applied.

Positive likelihood ratio per label is recall/(1-specificity)
and negative likelihood ratio is (1-recall)/specificity, as
defined by Deeks & Altman (2004), "Diagnostic tests 4:
likelihood ratios", BMJ 329,
168-169 (https://doi.org/10.1136/bmj.329.7458.168), shown beside
Youden's J. Macro values are the unweighted mean of the
defined per-label values, with the number of labels averaged
shown beside them. They are undefined (never an invented
infinity or 0) when recall or specificity is undefined or
the denominator is 0, and macro values are undefined when
no label is defined. No pass/fail band is sourced, so none
is applied.

Diagnostic odds ratio per label is (TP*TN)/(FP*FN), the ratio
of the positive to the negative likelihood ratio, as defined
by Glas et al. (2003), "The diagnostic odds ratio: a single
indicator of test performance", Journal of Clinical
Epidemiology 56,
1129-1135 (https://doi.org/10.1016/S0895-4356(03)00177-X), shown beside
the likelihood ratios. Macro diagnostic odds ratio is the
unweighted mean of the defined per-label values, with the
number of labels averaged shown beside it. It is
undefined (never an invented infinity or continuity correction) when
the label was neither predicted nor in any final or FP or FN
is 0, and macro diagnostic odds ratio is undefined when no
label is defined. No pass/fail band is sourced, so none is
applied.

Randolph free-marginal multirater kappa beside Fleiss' kappa
uses Randolph (2005), "Free-Marginal Multirater
Kappa (multirater kappa-free): An Alternative to Fleiss' Fixed-Marginal
Multirater Kappa", ERIC
ED490661 (https://files.eric.ed.gov/fulltext/ED490661.pdf): the same
observed agreement as Fleiss, expected agreement 1/q where q is
the number of rating categories — here every category in the
batch label set, including one nobody used, with q shown beside
the value — and kappa-free = (observed - 1/q) / (1 - 1/q).
Undefined (never 0) when no task qualifies or q < 2; no
pass/fail band is sourced, so none is applied.

Conger's kappa beside Fleiss' and Randolph's uses Conger (1980),
"Integration and generalization of kappas for multiple raters",
Psychological Bulletin 88(2),
322-328 (https://doi.org/10.1037/0033-2909.88.2.322): the same observed
agreement, with chance agreement averaged over labeler pairs from
each labeler's own category proportions instead of the pooled
shares Fleiss uses. Because those proportions belong to named
labelers, it is shown only when the same set of three or more
labelers rated every included task, with the panel size beside
it; a varying panel, no included task, or chance agreement 1 is
undefined (never 0 or 1), and no pass/fail band is sourced, so
none is applied.

Light's kappa beside Fleiss', Randolph's and Conger's uses
Light (1971), "Measures of response agreement for qualitative
data: Some generalizations and alternatives", Psychological
Bulletin 76(5), 365-377 (https://doi.org/10.1037/h0031643):
Cohen's kappa for every pair of labelers in the same fixed
panel of three or more, averaged over the pairs, with the pair
count beside it. Undefined (never 0 or 1) when the panel
varies, no task qualifies, or any pair's chance agreement is
1 — never a mean over the remaining pairs — and no pass/fail
band is sourced, so none is applied.

The median kappa beside the labeler pair matrix is the middle
defined pair kappa (the mean of the two middle values for an even
count), after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location. Pairs whose kappa is undefined stay
out of it; undefined when no pair kappa is defined, and no
pass/fail band is sourced, so none is applied.

The median task agreement beside Fleiss observed agreement is
the middle per-task agreement P_i of the included tasks (the
mean of the two middle values for an even count), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when no task qualifies; no
pass/fail band is sourced, so none is applied.

The unanimous-task count and share beside the kappas are plain
counts over the same included tasks: a task is unanimous when
every current answer on it carries the same label (its Fleiss
P_i is 1). The share is undefined when no task qualifies and a
real 0 when no included task is unanimous; no band is applied.

Balanced accuracy per labeler is macro recall, the mean of per-label
recall over labels with support, as in scikit-learn's
`balanced_accuracy_score` (https://scikit-learn.org/stable/modules/generated/sklearn.metrics.balanced_accuracy_score.html),
with the averaged label count shown beside it. Undefined (never 0)
when no label has support; no pass/fail band is sourced, so none is
applied.

G-mean per labeler beside balanced accuracy is the geometric mean
of per-label recall over labels with support, the k-th root of the
product of the k recalls, as proposed by Kubat & Matwin (1997),
"Addressing the curse of imbalanced training sets: one-sided
selection", Proceedings of the 14th International Conference on
Machine Learning (ICML 1997). A label with no support is excluded
and the label count is shown beside it; a supported label never
found gives a real 0. Undefined (never 0) when no label has
support; no pass/fail band is sourced, so none is applied.

Shannon entropy of the final label distribution on the Label balance
page uses Shannon (1948) (https://doi.org/10.1002/j.1538-7305.1948.tb01338.x):
H = -sum p log2 p
in bits over labels present (count > 0; a target-only label does not
enter k), effective labels 2^H, and Pielou evenness, the
normalized entropy H/log2(k), uses Pielou (1966), The measurement
of diversity in different types of biological collections,
Journal of Theoretical Biology 13, 131-144: observed entropy as a
share of the maximum for the labels present. Undefined with no
finals and when one label is present; no balanced/unbalanced band
is sourced, so none is applied.

Simpson diversity of the same distribution uses
Simpson (1949) (https://doi.org/10.1038/163688a0): Gini-Simpson 1 - sum p^2 over
labels present, inverse Simpson 1 / sum p^2 beside it. Undefined
with no finals; no band is sourced, so none is applied.

Brillouin diversity of the same distribution uses
Brillouin (1956), as in Magurran, Measuring Biological
Diversity (2004): (log2(N!) - sum log2(ni!)) / N in bits over labels present, the
finals treated as the whole finite collection rather than a
sample. Undefined with no finals; no band is sourced, so none
is applied.

Margalef richness of the same distribution uses Margalef (1958),
Information theory in ecology, General Systems 3,
36-71: (S - 1) / ln(N), S labels present and N the final total, richness
scaled by the log of the sample size. Undefined with no finals
and at N = 1 (ln 1 = 0); one label present over more finals is a
true 0. No rich/poor band is sourced, so none is applied.

Menhinick richness of the same distribution uses Menhinick (1964),
A comparison of some species-individuals diversity indices applied
to samples of field insects, Ecology 45,
859-861 (https://doi.org/10.2307/1934933): S / sqrt(N), S labels present
and N the final total, richness scaled by the square root of the
sample size. Undefined with no finals. No rich/poor band is
sourced, so none is applied.

The bias-corrected Chao1 richness estimate of the same
distribution uses Chao (1984), Nonparametric estimation of
the number of classes in a population, Scandinavian Journal
of Statistics 11, 265-270: S + f1(f1-1)/(2(f2+1)), S labels
present, f1 labels with one final and f2 labels with two,
estimating how many labels the finals may not have shown
yet. Undefined with no finals. No rich/poor band is
sourced, so none is applied.

Fisher's alpha of the same distribution uses Fisher, Corbet
and Williams (1943), The relation between the number of
species and the number of individuals in a random sample of
an animal population, Journal of Animal Ecology 12,
42-58 (https://doi.org/10.2307/1411): the alpha solving
S = alpha ln(1 + N/alpha), S labels present and N the final
total. Undefined with no finals and when S = N, where no
finite alpha solves it. No rich/poor band is sourced, so
none is applied.

Good's sample coverage estimate of the same distribution
uses Good (1953), The population frequencies of species
and the estimation of population parameters, Biometrika
40, 237-264: 1 - f1/N, f1 labels with one final and N
the final total, estimating the share of the next final
expected to carry a label already seen. Undefined with
no finals. No rich/poor band is sourced, so none is
applied.

Berger-Parker dominance of the same distribution uses Berger
and Parker (1970), Diversity of planktonic foraminifera in
deep-sea sediments, Science 168,
1345-1347 (https://doi.org/10.1126/science.168.3937.1345): the largest
final count divided by the final total, the share held by
the commonest label. Undefined with no finals. No
dominant/not-dominant band is sourced, so none is applied.

McIntosh evenness of the same distribution uses
McIntosh (1967), An index of diversity and the relation of certain
concepts to diversity, Ecology 48,
392-404: (N - sqrt(sum ni^2)) / (N - N/sqrt(S)), S labels present and
N the final total, how evenly the finals spread over the
labels present. Undefined with no finals and with one label
present, where the denominator is 0. No even/uneven band is
sourced, so none is applied.

Simpson evenness of the same distribution uses
Simpson (1949) (https://doi.org/10.1038/163688a0) and Magurran,
Measuring Biological Diversity (2004): inverse Simpson
over the labels present, (1 / sum p^2) / S, the effective
label count as a share of the labels present. Undefined
with no finals; a real 1 with one label present. No
even/uneven band is sourced, so none is applied.

The Tukey trimean on the Labeler throughput page
is (Q1 + 2*median + Q3) / 4 of recorded lead-time seconds, with the
type-7 quartiles above, after Tukey (1977), Exploratory Data
Analysis, Addison-Wesley. Undefined with no recorded times; one
recorded time is its own trimean. No fast/slow band is sourced, so
none is applied.

The median absolute deviation on the Labeler throughput page is
the unscaled median(|x_i - median(x)|) of recorded lead-time
seconds, after Hampel (1974), The influence curve and its role in
robust estimation, Journal of the American Statistical Association
69, 383-393 (https://doi.org/10.1080/01621459.1974.10482962). No
1.4826 scaling factor is applied. Undefined with no recorded
times; one recorded time gives a real 0. No fast/slow band is
sourced, so none is applied.

Fastest, slowest, and range of recorded lead-time seconds on the
Labeler throughput page are the smallest and largest recorded
seconds and slowest - fastest, after the NIST/SEMATECH e-Handbook
of Statistical Methods, 1.3.5.6 Measures of Scale (range is the
largest value minus the smallest). Undefined with no recorded
times; one recorded time gives fastest = slowest and a real range
of 0. No fast/slow band is sourced, so none is applied.

Lead-time quartiles on the Labeler throughput page use the
inclusive linear-interpolation sample quantile definition of
Hyndman and Fan (1996), Sample quantiles in statistical packages,
The American Statistician 50(4), 361-365, type 7: sorted position
`1 + (n - 1) * p` for p = 0.25 and 0.75, with the interquartile
range Q3 - Q1 beside the mean and median recorded seconds.
Undefined with no recorded times; one recorded time gives
Q1 = Q3 = that time and a real IQR of 0. No fast/slow band is
sourced, so none is applied.

The median review turnaround is the middle turnaround in days of
the standing reviewed packets (the mean of the two middle values
for an even count), beside the average and longest, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location (the median is the middle value of the ordered data).
Undefined when nothing has been reviewed; pending and withdrawn
packets stay out. The review target itself remains the QA lead's
declared choice, so no target is sourced or invented here.

The median open load on the Labeler load page is the middle
open load (pending plus rework) across the roster labelers,
each weighing equally including one with nothing open (the
mean of the two middle values for an even count), beside the
totals, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Undefined for an empty
roster; no open work anywhere is a real median of 0.00. No
typical-load target is sourced, so none is applied.

The median error rate across active reviewed review samples is
the middle exact errors / reviewed rate after sorting, each
active sample with a reviewed task weighing equally whatever its
size (the mean of the two middle rates for an even count), after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Unreviewed and cancelled samples stay
outside; undefined when no active sample has a reviewed task. No
error-rate target is sourced, so none is applied.

The median reviewed tasks per active reviewed review sample is
the middle reviewed count after sorting over the same active
samples with a reviewed task, each weighing equally (the mean
of the two middle counts for an even count), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Unreviewed and cancelled samples stay
outside; undefined when no active sample has a reviewed task.
No typical reviewed count is sourced, so none is applied.

The median days to finish on the Rework queue page is the middle
value of done date minus assigned date over the standing done
entries, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Undefined when nothing is
done; done the same day is a real 0.0. No finish-time target is
sourced, so none is applied.

The median margin on the Quality gate page is the middle signed
observed-minus-threshold value in percentage points over the
standing gates with a defined observed percent (the mean of the
two middle values for an even count), after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location (the median is the middle value of the ordered data). Withdrawn
and undefined gates stay outside; undefined when none is defined.
The threshold itself remains the QA lead's declared choice, so no
threshold is sourced or invented here.

The median done percent of shift handovers is the middle done
share of the standing handovers with standing items, each
handover weighing equally (the mean of the two middle values for
an even count), after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Withdrawn
handovers and handovers with no standing items stay outside;
undefined when none remain. No done-share target is sourced, so
none is applied.

The median items per standing handover (`median_items_per_handover`)
is the middle open-plus-done count of the standing shift
handovers, each handover weighing equally including one with no
items at a true 0 (the mean of the two middle values for an even
count), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Withdrawn handovers stay
outside; undefined when no standing handover remains. No typical
item count is sourced, so none is applied.

The median handovers per creator (`median_handovers_per_creator`)
is the middle standing-handover count per named creator of the
shift handovers, each named creator weighing equally (the mean
of the two middle values for an even count), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Withdrawn handovers stay outside, a
creator with no standing handover is not invented as a zero;
undefined when no named creator remains. No typical handover
count per creator is sourced, so none is applied.

The median days to finish span review is the middle finish time
in days (done date minus assigned date, the mean of the two
middle values for an even count) of the standing done span review
entries, beside the done share, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location (the median is the middle value of the ordered data). Undefined
when nothing is done; open and withdrawn entries stay out. No
finish-time target is sourced, so none is invented.

The median best on the Guideline quiz page is the middle best
standing percent across attempted labelers (the mean of the two
middle values for an even count), after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
Undefined when nobody has a standing attempt. The pass mark
itself remains the QA lead's declared choice.

The median answer time on the Item questions page is the middle
answered-at minus created-at duration in hours over the standing
answered notes (the mean of the two middle values for an even
count), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location (the median is the middle
value of the ordered data). Undefined when no standing note is
answered; open, reopened, and withdrawn notes stay outside. No
answer-time target is sourced, so none is applied.

The median session entries on the Calibration page is the
middle standing-entry count across standing sessions (the mean
of the two middle counts for an even number of sessions), after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Every standing session weighs equally
beside the standing total; a session whose entries are all
withdrawn stays out, and the median is undefined when no
session stands. No session size is sourced as a target, so none
is applied.

Calibration session consensus quartiles use the same inclusive
linear-interpolation definition (Hyndman and Fan 1996, type 7)
over the exact consensus share of every standing session, beside
the median session share. Undefined when no session stands; one
standing session gives Q1 = Q3 = its share and a real IQR of
0.00 percentage points. No spread target is sourced, so none is
applied.

Heip evenness of the same distribution uses Heip (1974),
A new index measuring evenness, Journal of the Marine
Biological Association of the United Kingdom 54,
555-557 (https://doi.org/10.1017/S0025315400022736): (effective
labels - 1) / (S - 1), S labels present and
effective labels 2^H from the Shannon entropy above, the
Shannon effective count rescaled between one label and
all S. Undefined with no finals and with one label
present, where the denominator is 0. No even/uneven band
is sourced, so none is applied.

Buzas-Gibson evenness of the same distribution uses Buzas
and Gibson (1969), Species diversity: benthonic
foraminifera in western North Atlantic, Science 163,
72-75: effective labels / S, S labels present and
effective labels 2^H from the Shannon entropy above, the
Shannon effective count as a share of the labels present.
Undefined with no finals; a real 1 with one label
present. No even/uneven band is sourced, so none is
applied.

The median final label share of the same distribution is
the middle final share percent over the labels
present (the mean of the two middle shares for an even count),
by the median definition in NIST/SEMATECH e-Handbook
1.3.5.1, Measures of Location (the median is the middle
value of the ordered data). A target-only label stays out
of the median. Undefined with no finals; a real 100.0000%
with one label present. No balanced/unbalanced band is
sourced, so none is applied.

The Hellinger distance between two batches' final label
distributions on the Label drift page uses
Hellinger (1909) (https://doi.org/10.1515/crll.1909.136.210): for discrete shares
p and q, H = sqrt(1 - sum sqrt(p_i * q_i)), range 0 to 1;
identical distributions give 0 and disjoint labels give 1.
Undefined (never 0) when either batch has no finals; no drift
threshold is sourced, so none is applied.

The Bhattacharyya coefficient beside it uses Bhattacharyya (1943),
On a measure of divergence between two statistical populations
defined by their probability distributions, Bulletin of the
Calcutta Mathematical Society 35, 99-109: BC = sum sqrt(p_i * q_i),
range 0 to 1; identical distributions give 1 and disjoint labels
give 0. Undefined (never 0) when either batch has no finals; no
drift threshold is sourced, so none is applied.

The cosine similarity between two batches' final label share
distributions on the same page uses Salton & McGill (1983),
Introduction to Modern Information Retrieval, McGraw-Hill:
sum(p_i * q_i) / sqrt(sum p_i^2 * sum q_i^2), range 0 to 1 for
shares; identical direction gives 1 and disjoint labels give 0.
Undefined (never 0) when either batch has no finals; no drift
threshold is sourced, so none is applied.

The directed Kullback-Leibler divergence D(this batch ||
other batch) on the same page, in bits, uses Kullback &
Leibler (1951), On information and sufficiency, Annals of
Mathematical Statistics 22(1),
79-86 (https://doi.org/10.1214/aoms/1177729694):
sum p_i log2(p_i / q_i) over labels present in this batch, so
direction matters and swapping the batches changes the value.
Identical distributions give 0. Undefined (never 0, never an
invented infinity or a smoothed value) when either batch has
no finals or a label present in this batch is absent from the
other; no drift threshold is sourced, so none is applied.

The symmetric Jeffreys divergence beside it, in bits, uses
Jeffreys (1946), An invariant form for the prior probability
in estimation problems, Proceedings of the Royal Society A
186, 453-461: sum (p_i - q_i) log2(p_i / q_i), equivalently
D(this batch || other batch) + D(other batch || this batch),
so swapping the batches does not change it. Identical
distributions give 0. Undefined (never 0, never an invented
infinity or a smoothed value) when either batch has no finals
or a label present in either batch is absent from the other;
no drift threshold is sourced, so none is applied.

The Morisita-Horn similarity between two batches' final label
share distributions on the same page uses Morisita (1959),
Measuring of interspecific association and similarity between
communities, Memoirs of the Faculty of Science, Kyushu
University, Series E (Biology) 3, 65-80, and Horn (1966),
Measurement of "overlap" in comparative ecological studies,
American Naturalist 100(914), 419-424:
2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2), range 0 to 1;
identical distributions give 1 and disjoint labels give 0.
Undefined (never 0) when either batch has no finals; no drift
threshold is sourced, so none is applied.

The Canberra distance over the two batches' final label shares
on the same page uses Lance & Williams (1967), Mixed-data
classificatory programs. I. Agglomerative systems, Australian
Computer Journal 1(1), 15-20:
sum |p_i - q_i| / (p_i + q_i), so each label's share change is
weighed against how common the label is in the two batches
together. Identical distributions give 0, a label present in
only one batch contributes 1, and disjoint labels give one per
label present. Undefined (never 0) when either batch has no
finals; no drift threshold is sourced, so none is applied.

The Bray-Curtis dissimilarity over the two batches' final
label counts on the same page uses Bray & Curtis (1957), An
ordination of the upland forest communities of southern
Wisconsin, Ecological Monographs 27(4),
325-349 (https://doi.org/10.2307/1942268):
sum |a_i - b_i| / (total A + total B), range 0 to 1. Unlike
the share measures, a difference in batch size counts too:
identical counts give 0, identical shares at different
totals give a positive value, and disjoint labels give 1.
Undefined (never 0) when either batch has no finals; no
drift threshold is sourced, so none is applied.

The symmetric chi-square distance over the two batches' final
label shares on the same page uses Nielsen & Nock (2013), On
the chi square and higher-order chi distances for approximating
f-divergences, IEEE Signal Processing Letters 21(1),
10-13 (https://doi.org/10.1109/LSP.2013.2288355):
sum (p_i - q_i)^2 / (p_i + q_i), range 0 to 2. Identical
distributions give 0 and disjoint labels give 2.
Undefined (never 0) when either batch has no finals; no drift threshold
is sourced, so none is applied.

The Ruzicka similarity over the two batches' final label shares
on the same page uses Ruzicka, M. (1958), Anwendung
mathematisch-statisticher Methoden in der
Geobotanik (synthetische Bearbeitung von Aufnahmen), Biologia, Bratislava
13, 647-661: sum min(p_i, q_i) / sum max(p_i, q_i), range 0 to
1. Identical distributions give 1 and disjoint labels give 0.
Undefined (never 0) when either batch has no finals; no drift
threshold is sourced, so none is applied.

Herfindahl concentration of assignment shares on the Assignment
fairness page is the sum of squared actual shares as
fractions (0 to 1), as in the Herfindahl-Hirschman
index (https://www.justice.gov/atr/herfindahl-hirschman-index), with the
effective number of labelers as its reciprocal. Undefined (never
0) with no standing assignments; no concentration band is sourced,
so none is applied.

The Gini coefficient of standing assignment counts on the same page
is the average of all pairwise absolute differences over the rows
shown (assigned or targeted labelers), normalized by twice the
mean, as the World Bank defines the Gini
index (https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SI.POV.GINI);
0 is perfect equality. Undefined (never 0) with no standing
assignments; no fair/unfair band is sourced, so none is applied.

The Theil T inequality of standing assignment counts on the same
page is sum s_i * ln(n * s_i) over the rows shown, s_i the actual
share as a fraction and n the row count, after Theil (1967),
Economics and Information
Theory (https://en.wikipedia.org/wiki/Theil_index); a zero-count row
contributes 0, 0 is perfect equality, and one labeler carrying
all gives ln(n). Undefined (never 0) with no standing
assignments; no fair/unfair band is sourced, so none is applied.

The Theil L (mean log deviation) of standing assignment counts
on the same page is (1/n) * sum ln(mean / count) over the rows
shown, the second Theil measure beside Theil T, after
Theil (1967), Economics and Information
Theory (https://en.wikipedia.org/wiki/Theil_index); 0 is perfect
equality, and a zero-count row makes ln(mean / 0) undefined, so
the index is undefined then, never a large invented number.
Undefined (never 0) with no standing assignments; no
fair/unfair band is sourced, so none is applied.

The Hoover index of standing assignment counts on the same page
is half the sum of |share - 1/n| over the rows shown, the share
of assignments that would have to move for equal load, after
Hoover (1936), The measurement of industrial localization,
Review of Economics and Statistics 18,
162-171 (https://en.wikipedia.org/wiki/Hoover_index); 0 is perfect
equality and one labeler carrying all gives (n-1)/n.
Undefined (never 0) with no standing assignments; no fair/unfair band is
sourced, so none is applied.

The coefficient of variation of standing assignment counts on
the same page is the population standard deviation over the
rows shown divided by their mean, the relative spread of
Pearson (1896), Mathematical contributions to the theory of
evolution, Philosophical Transactions of the Royal Society A
187,
253-318 (https://en.wikipedia.org/wiki/Coefficient_of_variation); 0 is
perfect equality and one labeler carrying all among two rows
gives 1. Undefined (never 0) with no standing assignments; no
fair/unfair band is sourced, so none is applied.

The Atkinson index of standing assignment counts on the same
page is taken at inequality aversion epsilon = 1, named
wherever the value appears because the index needs that
parameter: the equally distributed equivalent is then the
geometric mean, so the index is 1 minus the geometric mean of
the counts over the rows shown divided by their arithmetic
mean, after Atkinson (1970), On the measurement of inequality,
Journal of Economic Theory 2,
244-263 (https://en.wikipedia.org/wiki/Atkinson_index); 0 is perfect
equality and a zero-count row makes the geometric mean 0, so
the index is exactly 1. Undefined (never 0) with no standing
assignments; no fair/unfair band is sourced, so none is applied.

Jain's fairness index of standing assignment counts on the same
page is (sum x)^2 / (n * sum x^2) over the rows shown, after
Jain, Chiu & Hawe (1984), A Quantitative Measure of Fairness and
Discrimination for Resource Allocation in Shared Computer
Systems,
DEC-TR-301 (https://en.wikipedia.org/wiki/Fairness_measure); 1 is perfect
equality and one labeler carrying all gives the 1/n floor.
Undefined (never 0) with no standing assignments; no fair/unfair
band is sourced, so none is applied.

The busiest-to-least load ratio of standing assignment counts
on the same page is the largest count over the rows shown
divided by the smallest, so how many times the least loaded
labeler's load the busiest carries, beside Jain's index. 1 is
perfect equality; a zero-count row makes the division
undefined, never a large invented number. Undefined (never 0)
with no standing assignments; no fair/unfair band is sourced,
so none is applied.

The median assigned count of standing assignment counts on
the same page is the middle count over the rows shown, or
the mean of the two middle counts for an even number of
rows, after NIST/SEMATECH e-Handbook
1.3.5.1 (https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
A zero-count row still counts as a row. Undefined (never 0)
with no standing assignments; no typical-load target is
sourced, so none is applied.

The Pareto ranking of error causes on the Error-cause trend page
sorts causes by dated-error count, largest first (ties by name),
with each cause's share percent of the dated total and the
cumulative percent, as in the Pareto chart of Juran & De Feo,
Juran's Quality Handbook. The cumulative is computed from exact
counts, so the last cause reaches 100.00. Errors with no
adjudication date stay beside the weeks and never enter the
denominator; with no dated errors the ranking is empty. No 80/20
cutoff or vital-few verdict is sourced as a rule for this team, so
none is applied. Beside each week's counts, each cause carries
its share percent of that week's dated errors (count divided by
the week total); a cause absent that week is a real 0.00
percent, and not-dated errors never enter a week denominator.
Beside the ranking, the concentration of the dated errors over
causes is the Herfindahl-Hirschman index: the sum of the squared
cause shares as fractions (0 to 1), as in Herfindahl (1950) and
Hirschman (1945) (https://www.justice.gov/atr/herfindahl-hirschman-index).
One
cause only is a real 1.0000; with no dated errors it is
undefined, never an invented 0, and no
concentrated/not-concentrated band is sourced, so none is
applied. Beside the weekly totals on the same page, the median
weekly dated errors is the middle listed-week total (the mean
of the two middle totals for an even count of listed weeks),
after NIST/SEMATECH e-Handbook
1.3.5.1 (https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
Only weeks with dated errors are listed, so an unlisted
calendar week is not counted as a zero week, and not-dated
errors stay out. With no listed week it is undefined, never 0;
no weekly-error target is sourced, so none is applied.
`median_weekly_errors` rides on every error-trend CSV row.

The disagreement-aging quartiles on the Disagreement aging page,
its printable queue, the all-batches printable register, and both
aging CSVs are the first and third quartiles and interquartile
range of the signed whole-day ages, by the inclusive
linear-interpolation definition of Hyndman & Fan (1996), Sample
Quantiles in Statistical Packages, The American Statistician
50(4), 361-365 (https://doi.org/10.1080/00031305.1996.10473566),
type 7: sorted position 1 + (n - 1) * p for p = 0.25 / 0.75,
IQR = Q3 - Q1. Future-dated rows keep their signed age in the
same population as the median and mean and stay named.
Undefined (never 0) with nothing blocking; one age gives Q1 = Q3 = that age
and a real IQR of 0. Beside them the median absolute
deviation (MAD) of the same signed ages, median(|age - median age|), by
Rousseeuw & Croux (1993), Alternatives to the Median Absolute
Deviation, Journal of the American Statistical Association
88(424), 1273-1283: undefined with nothing blocking, a real 0
for one age, and `age_mad_days` on every row of both aging CSVs.
Beside them the age range, oldest signed age minus youngest
signed age over the same population: undefined with nothing
blocking, a real 0 for one age, and `age_range_days` on every
row of both aging CSVs. No late or SLA band is sourced for the
range either, so none is applied.
No late or SLA band is sourced, so none is applied; the maximum
wait remains the lead's own entry.

The median labeler completion on the Workload page is the middle
per-labeler completion percent (completed / assigned per labeler;
the mean of the two middle percents for an even count), the
type 7 quantile at p = 0.5 of Hyndman and Fan (1996), Sample
quantiles in statistical packages, The American Statistician
50(4), 361-365 (https://doi.org/10.1080/00031305.1996.10473566),
over labelers with assignments in the declared range only. It
stands beside the pooled overall completion percent, which
weights every assignment equally. Undefined when nobody was
assigned; no completion target is sourced, so none is applied.
`overall_completion_percent`, `median_labeler_completion_percent`,
and `median_labeler_completion_labelers` ride on every workload
CSV row.

The median scored confidence on the Prediction uncertainty queue
page is the middle deciding confidence over scored tasks (the
mean of the two middle values for an even count), by
NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1,
Measures of Location. No-score and no-prediction tasks stay out;
undefined when no task is scored. No confidence band is sourced,
so none is applied, and the threshold remains the lead's own
entry. `median_confidence` rides on every uncertainty CSV row.

The median labeler days on the Completion forecast page is the
middle forecast-days value over the labelers with remaining
work (the mean of the two middle values for an even count), with every
labeler weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Undefined when
no assigned work remains. The daily rates and start date remain
the QA lead's declared choices, and no target days value is
sourced, so none is applied.

The median remaining per labeler on the Completion forecast page
is the middle remaining-task count over the labelers with
remaining work in that batch (the mean of the two middle counts
for an even count), with every such labeler weighted equally,
beside the total remaining and the median labeler days on the
screen, the printable sheet, and the CSV row
`Median remaining per labeler`, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location.
A labeler with nothing left in the batch stays out rather than
counting as zero; undefined when no assigned work remains. No
typical remaining count is sourced, so none is applied.

The median remaining per batch beside the remaining-work
register is the middle assigned pending + rework count per batch
across all batches (the mean of the two middle counts for an
even batch count), each batch weighted equally and counted once,
beside the register links on the Completion forecast screen,
beside the counts on the printable register, and on every
register CSV row (`median_remaining_per_batch`), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location:
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
Unassigned tasks and open disagreements stay separate and do
not enter the median. A batch with no assigned remaining work
counts as a real zero; with no batch at all the median is
undefined, never zero. No typical remaining count is sourced,
so none is applied.

The median remaining across batches per labeler beside the
remaining-work register is the middle total assigned pending
+ rework count per labeler with remaining work in any
batch (the mean of the two middle totals for an even labeler
count), each such labeler weighted equally, beside the
register links on the Completion forecast screen, beside the
counts on the printable register, and on every register CSV
row (`median_all_remaining_per_labeler`), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location:
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
Unassigned tasks and open disagreements stay separate and do
not enter the median. A labeler with no remaining work
anywhere is not invented as a zero; with no such labeler the
median is undefined, never zero. No typical remaining count
is sourced, so none is applied.

The median statement pay on the Hours and pay page is the
middle active pay-statement total in each declared
currency (the mean of the two middle values for an even count, exact
Decimal), beside the active totals per currency on the screen,
the printable list and the CSV, after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location. Cancelled statements stay out; a currency with no
active statement has no median, undefined and never 0. No
exchange rate and no typical-pay target is sourced, so none
is applied. `median_statement_pay` rides on every wages CSV
row, blank where its currency has no active statement.

The median statement hours beside it is the middle active
pay-statement hours in each declared currency (the mean of
the two middle values for an even count, exact Decimal),
after the same NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Cancelled statements
stay out; a currency with no active statement has no median,
undefined and never 0, and no typical-hours target is
sourced, so none is applied. `median_statement_hours` rides
on every wages CSV row, blank where its currency has no
active statement.

The median label rate on the Per-label agreement page is the
middle defined per-label rate (both-this-label pairs over both
plus mixed pairs per label; the mean of the two middle rates
for an even count), each defined label weighing equally however
many pairs touch it, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Undefined
labels stay out, and with no defined rate the median is
undefined, never 0. It stands beside the overall pair
agreement, which weights every pair equally, and rides on
every per-label CSV row as `median_label_rate`. No pass/fail
band is sourced, so none is applied.

The median absolute share change on the Label drift page is the
middle absolute share change in percentage points over the
labels present in either batch (the mean of the two middle
values for an even count, exact Decimal), beside the total
variation distance on the screen, the printable sheet and the
CSV, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. A batch with no finals
has no median, undefined and never 0. No drift threshold is
sourced, so none is applied.
`median_absolute_change_percent_points` rides on every drift
CSV row.

The median answer versions per task on the Answer revisions page
is the middle per-task answer-version count (the mean of the two
middle counts for an even number of tasks), beside the task and
answer-version counts on the screen, the printable sheet and the
CSV, after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location. Every displayed task counts once,
including an excluded task and an unanswered task at a real count
of 0; gold tasks never enter. With no tasks the median is
undefined, never 0. No typical revision count is sourced, so none
is applied. `median_answer_versions` rides on every revisions CSV
event row.

The revised share on the Answer revisions page is the revised
tasks (a task where some answer carries more than one version) as
a percent of all displayed tasks, two decimals half-up, beside
the task and revised counts on the screen, the printable sheet
and the CSV, from the same counts printed beside it. With no
tasks it is undefined, never 0; no revised task among tasks is a
true 0.00. No target share is sourced, so none is applied.
`revised_share_percent` rides on every revisions CSV event row.

The median active gold tasks per label on the gold coverage
screen is the middle count over the batch's whole label set,
uncovered labels included at zero (mean of the two middle
counts for an even number of labels), after the NIST/SEMATECH
e-Handbook of Statistical Methods, section
1.3.5.1 (https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
It stands beside the labels-covered count on the screen, the
printable sheet, and every CSV row as
`median_active_tasks_per_label`. No minimum gold per label is
sourced, so none is applied; with no labels at all the median
is undefined, never 0.

The median labeler gold score on the Gold tasks page is the
middle correct / answered score over the labelers who
answered (mean of the two middle scores for an even labeler count), each
labeler weighted equally and exact as a fraction, beside the
per-labeler scores on the screen, the printable gold report,
and every row of both CSVs as `median_labeler_score_percent`,
after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of
Location (https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
A labeler who answered nothing stays out; with nobody answered
the median is undefined, never 0. No pass bar is sourced, so
none is applied. It weights labelers, where the median
gold-task correct rate weights tasks.

The median answered per active gold task on the Gold item
difficulty screen is the middle answered count over every active
gold task, unanswered tasks included at a real 0 and withdrawn
tasks out (mean of the two middle counts for an even number of
active tasks), after the NIST/SEMATECH e-Handbook of Statistical
Methods, section 1.3.5.1, Measures of
Location (https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
It stands beside the answer totals and median gold-task correct
rate on the screen, the printable sheet, and every CSV row as
`median_answered_per_active_gold_task`. No typical answer-count
target is sourced, so none is applied; with no active gold task
the median is undefined, never 0.

The median line amount on a payout batch is the middle snapshot
line amount (the mean of the two middle amounts for an even
count, exact Decimal), beside the total, paid and remaining on
the screen, the printable sheet and the CSV summary rows, after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Paid and pending lines both stand in it,
because both are money the batch owes; a batch with no lines has
no median, undefined and never 0. No typical-line target is
sourced, so none is applied.

The median pattern size on the Repeated errors page is the
middle pattern count (the mean of the two middle counts for an
even number of patterns), each pattern weighing equally, beside
the uncategorised and total error counts on the screen, the
printable sheet and the CSV, after the NIST/SEMATECH e-Handbook
of Statistical Methods, 1.3.5.1 Measures of Location. No pattern
means undefined, never 0. No typical pattern size is sourced,
so none is imposed. `median_pattern_errors` rides on every
repeated-errors CSV row.

The median absolute difference from declared on the Dataset split
page is the middle of the three splits' absolute
actual-minus-declared share differences in percentage points,
beside the signed differences on the screen, the printable sheet
and the CSV, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. An empty population has no
median, undefined and never 0. No tolerance band is sourced, so
none is applied. `median_absolute_difference_points` rides on
every split CSV row.

## 6. CSV task lists

There is no canonical CSV schema for labeling tasks in the sources above.
Label Studio imports CSV/TSV task files and exports CSV with column names
taken from the labeling configuration's `from_name`/`to_name`
values (https://labelstud.io/guide/export.html, CSV section;
https://labelstud.io/guide/tasks.html). Consequence: Labelward confirms
which column is the task id, which is the text/image, and which (if any)
is an existing label, with the QA lead at import time. It does not guess
column meanings from header names alone, and a row it cannot read is an
error with its line number, never a silent skip.

The median credited rate beside the text span pair rates is the
middle pair credited rate (the mean of the two middle rates for an
even pair count), each pair weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when no pair was compared; no
pass/fail band is sourced, so none is applied.

The median share beside the selected statements' shares on the
Cost per final task page is the middle share (the mean of the
two middle shares for an even statement count), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when no share is defined; no
typical share is sourced, so none is applied, and
`median_selected_share_percent` rides on every cost CSV row.

The median batches per active project on the Projects page is the
middle batch count over active projects (the mean of the two
middle counts for an even project count), each active project
weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Merged and
withdrawn projects stay out; undefined when no project is active,
never 0, and no typical project size is sourced, so none is set.

The median history entries per active project on the Projects
page is the middle recorded-history entry count over active
projects (the mean of the two middle counts for an even project
count), each active project weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Merged and withdrawn projects stay out;
undefined when no project is active, never 0, and no typical
number of changes is sourced, so none is set.
`median_history_entries_per_active_project` rides on every
Projects CSV row.

The median standing batch tasks beside the batch list on the home
screen is the middle task count of the standing batches (the mean
of the two middle counts for an even number of standing batches),
after the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Archived batches stay out; with no standing
batch the median is undefined, never 0. No typical batch size is
sourced, so none is applied. `median_tasks` rides on every
Batches CSV row.

The median final tasks per label beside the dataset split counts
is the middle per-label final count over the labels present in
the split population (the mean of the two middle counts for an
even number of labels), each label weighted equally, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. It stands on the screen, the printable
sheet, and every CSV row as `median_final_tasks_per_label`.
Undefined when no final tasks are split, never 0; no typical
per-label count is sourced, so none is applied.

The median labels per standing batch beside the batch list on the
home screen is the middle label count of the standing
batches (the mean of the two middle counts for an even number of standing
batches), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Archived batches stay out;
with no standing batch the median is undefined, never 0. No
typical label-set size is sourced, so none is applied.
`median_labels` rides on every Batches CSV row.

The median entered overlap per standing batch beside the batch
list on the home screen is the middle double-labeled task count
the lead entered for a standing batch (the mean of the two middle
counts for an even number of such batches), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location. A standing batch with no overlap recorded yet stays
out and invents no zero; an entered 0 counts as recorded.
Archived batches stay out; with no standing batch carrying a
recorded overlap the median is undefined, never 0. No typical
overlap count is sourced, so none is applied; the overlap itself
stays the lead's own entered choice.
`median_overlap_per_standing_batch` rides on every Batches CSV
row.

The median finals per batch beside the month finals total is the
middle batch final count in the chosen period (the mean of the
two middle counts for an even batch count), each batch weighted
equally including one holding no finals, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when the period holds no batch;
no typical batch size is sourced, so none is applied, and
`median_batch_finals` rides on every month CSV row and in the
JSON report.

The median unlabeled per batch beside the month unlabeled total
is the middle batch unlabeled count in the chosen period (the
mean of the two middle counts for an even batch count), each
batch weighted equally including one holding none, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when the period holds no batch;
no typical unlabeled count is sourced, so none is applied, and
`median_batch_unlabeled` rides on every month CSV row, every
month-batches CSV row, and in the JSON report.

The median excluded per batch on the printable month batches
sheet is the middle batch excluded count in the chosen
period (the mean of the two middle counts for an even batch count),
each batch weighted equally including one holding none, after
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Undefined when the period holds no
batch; no typical excluded count is sourced, so none is
applied, and `median_month_excluded_per_batch` rides on every
month-batches CSV row as the last column.

The median submitted per labeler beside the month labeler rows
is the middle submitted count among the chosen period's labeler
rows (the mean of the two middle counts for an even labeler
count), each labeler weighted equally including one who
submitted none, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Undefined
when the period holds no labeler row; no typical submitted
count is sourced, so none is applied, and
`median_submitted_per_labeler` rides on every month CSV row,
every month-labelers CSV row, and in the JSON report.

The median assignments per batch on one labeler's queue screen
and printable labeler report is the middle per-batch assignment
count (the mean of the two middle counts for an even number of
batches), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Every batch with at least
one assignment for that labeler counts once, beside the assignment
total on the screen, the printable sheet, and every report CSV row
as `median_assignments_per_batch`. No assignments means
undefined (blank in CSV), never 0. No typical batch size is sourced, so none
is applied.

The median open assignments per batch on one labeler's queue
screen and printable queue sheet is the middle open
count (pending plus rework) per batch in that queue (the mean of the
two middle counts for an even number of batches), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Every batch in the queue counts once,
including a batch with nothing open at its recorded zero, beside
the open total on the screen, the printable sheet, and every
queue CSV row as `median_open_assignments_per_batch`. No
assignments means undefined (header-only CSV), never 0. No
typical open count is sourced, so none is applied.

The median finals per label beside the final total in the batch
summary is the middle per-label final count over every label in
the batch label set (the mean of the two middle counts for an
even number of labels), after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. A label with
no finals counts a real 0; with no labels the median is
undefined, never 0. No typical finals-per-label count is
sourced, so none is applied. `median_finals_per_label` is a
summary row in the batch summary CSV.

The median backup size on the Backup page is the middle backup
size in bytes over the backups listed in the entered folder (the
mean of the two middle sizes for an even backup count), each
backup weighted equally with or without a manifest, beside the
backup count and total bytes on the screen, the printable sheet
and the CSV, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. With no backup listed
the median is undefined, never 0. No typical backup size is
sourced, so none is applied. `median_backup_size_bytes` rides
on every backups CSV row.

The median files per delivery version beside the delivery
versions on the Deliver screen is the middle per-version file
count (the mean of the two middle counts for an even number of
versions), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Every recorded version
counts once, including a version with no files; files with no
version number stay out. With no delivery version the median is
undefined, never 0. No typical files per version is sourced, so
none is applied. `median_files_per_version` rides on every
delivery-history CSV row.

The median categorised errors per named cause category beside
the cause categories on the Repeated errors page is the middle
per-category count (the mean of the two middle counts for an
even number of named categories), each named category weighing
equally including a not-used-yet category at a real 0, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Uncategorised errors stay outside; no
named category means undefined, never 0. No typical category
size is sourced, so none is imposed. `median_category_errors`
rides on every cause-category CSV row.

The median error patterns per named cause category beside the
cause categories on the Repeated errors page is the middle
per-category pattern count (the mean of the two middle counts
for an even number of named categories), each named category
weighing equally including a not-used-yet category at a real 0,
after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location. Uncategorised patterns stay
outside; no named category means undefined, never 0. No typical
category pattern count is sourced, so none is imposed.
`median_category_patterns` rides on every cause-category CSV
row.

The median assignments per active labeler on the Labelers roster
is the middle assignment count over active labelers (the mean of
the two middle counts for an even labeler count), each active
labeler weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. Labelers
recorded as left stay out; undefined when no labeler is active,
never 0, and no typical workload is sourced, so none is set.
`median_assignments_per_active_labeler` rides on every roster
CSV row.

The median answers per task beside the batch task counts is the
middle active-answer count over every listed task (the mean of
the two middle counts for an even task count), each task
weighted equally including one with no active answer, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. Withdrawn answers stay out; undefined
when the batch lists no task; no typical answers-per-task is
sourced, so none is applied, and `median_answers_per_task`
rides on every tasks CSV row.

## 7. What has no source, and is therefore the QA lead's choice

- The label set for a batch (except COCO categories, which arrive in the
  file).
- How much of the batch is double-labeled.
- The quality bar for sending work back, and any pass/fail reading of
  kappa or alpha.
- The box-overlap rule for calling two image boxes "the same".
- Date formats in incoming files: the program accepts the formats it can
  read unambiguously, shows the QA lead how it read them, and reports a
  date it cannot read as an error with its line/record number instead of
  guessing day/month order.

Median active answers per blocking task, shown beside the
adjudication triage blocking count and share:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each blocking task's active-answer count, each
  blocking task weighted equally. Agreed, adjudicated, and
  excluded tasks stay out; with no blocking task the median is
  undefined, never zero, and no typical answer count is applied.

Median versions per issued period, shown beside the issued
reports register on the Periods screen, its printable register
and every register CSV row:

Median finals per label for the chosen period, shown beside the
final-label counts on the Periods screen and printable periods
sheet, and on the periods CSV period
row (`median_period_finals_per_label`):

Median events per kind, shown beside the batch event-log kind
counts on the batch screen, the printable log and every events
CSV row:

Median archive decisions per batch, shown beside the all-batch
batch-archive decisions register on the batch archive screen,
its printable register and every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each issued period's version count, each issued
  period weighted equally, withdrawn versions included because
  each is still a version in the register. With no issued period
  the median is undefined, never zero, and no typical version
  count is applied. `median_versions_per_issued_period` rides on
  every issued-register CSV row.
- The values are the period's per-label final counts, each label
  weighted equally including a real zero. With no label counts
  the median is undefined, never zero, and no typical
  finals-per-label count is applied.
- The values are each recorded kind's event count in the whole
  log, each kind weighted equally. Kinds with no event are not
  invented rows; with no events the median is undefined, never
  zero, and no typical events-per-kind count is applied.
  `median_events_per_kind` rides on every events CSV row.

- The values are each named batch's recorded archive/restore
  decision count, each such batch weighted equally; batch
  names are unique, so counting by the printed name counts
  batches. A batch with no recorded decision is not in the
  register and is not invented as a zero. With no decision at
  all the median is undefined, never zero, and no typical
  decision count is applied. `median_decisions_per_batch`
  rides on every register CSV row.
Drill share of year archives, shown beside the archives and
tombstones register on the Periods screen, its printable
register and every register CSV row:

- The share is archives with a recorded restore drill over all
  archives, two decimals half-up, read from the same archive
  rows the register prints. With no archive the share is
  undefined, never zero; archives with no drill yet are a true
  0.00%. No drill-share target is sourced, so none is imposed,
  and `drill_share_percent` rides on every archives-register
  CSV row.

Median archives per creator, shown beside the archives and
tombstones register on the Periods screen, its printable
register and every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  Measures of Location: the median is the middle value, or
  the mean of the two middle values for an even count. Here
  each named creator's recorded archive count is one value,
  each such creator weighted equally, read from the same
  archive rows the register prints. An archive with no
  recorded creator stays outside the median, with no creator
  invented for it; a creator with no archive is not in the
  register and is not invented as a zero. With no named
  creator at all the median is undefined, never zero,
  tombstones stay outside, and no typical archive count is
  applied. `median_archives_per_creator` rides on every
  archives-register CSV row.

Median assignments per label on the Per-label agreement page,
shown beside the median label rate on the screen and printable
sheet, and on every per-label CSV
row (`median_label_assignments`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are the per-label assignment counts over included
  tasks, every label in the label set weighted equally
  including a real zero for an unused label. With no labels
  the median is undefined, never zero, and no typical
  assignments-per-label count is applied.

Imported share of records read, shown beside the records
read/imported/rejected counts on the import report screen and
printable sheet, and on every import CSV
row (`imported_share_percent`):

- The share is imported records over records read as a percent,
  two decimals half-up, from the same counts printed beside it.
  No records read is undefined, never zero; zero imported from
  records read is a true 0.00%. No target share is applied.

Median imported records per standing import report, shown beside
the standing sums on the printable import reports sheet and on
every Import reports CSV
row (`median_imported_per_standing_report`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are the imported-record counts of the standing
  import reports, each standing report weighted equally. A
  reversed report stays outside, as it stays outside the
  standing sums; a standing report that imported nothing counts
  its recorded zero. With no standing report the median is
  undefined, never zero, and no typical import size is applied.

Median acceptance decisions per batch, shown on the batch screen
beside the acceptance register links, the printable
across-batches register and every register CSV row:

- The values are each named batch's recorded acceptance decision
  count (accepted singles and undone acceptances), each such
  batch weighted equally; batch names are unique, so counting by
  the printed name counts batches. A batch with no recorded
  decision is not in the register and is not invented as a zero.
  With no decision at all the median is undefined, never zero,
  and no typical decision count is applied.
  `median_acceptance_decisions_per_batch` rides on every
  register CSV row.

Median acceptance decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row:

- The values are each named actor's recorded acceptance
  decision count across batches (accepted singles and undone
  acceptances), each such actor weighted equally; the median
  is the middle count, or the mean of the two middle counts
  for an even actor count (NIST/SEMATECH e-Handbook 1.3.5.1).
  A decision with no recorded actor stays outside, with no
  actor invented for it; an actor with no recorded decision
  is not invented as a zero. With no named actor at all the
  median is undefined, never zero, and no typical decision
  count is applied. `median_all_acceptance_decisions_per_actor`
  rides on every register CSV row.

Deliverable share of imported tasks, shown beside the delivery
plan counts on the Deliver screen, its printable plan and every
plan CSV row:

- The share is deliverable tasks over imported tasks, two
  decimals half-up, read from the same delivery plan rows the
  counts beside it print. With nothing imported the share is
  undefined, never zero; zero deliverable from imported tasks
  is a true 0.00%. No deliverable-share target is sourced, so
  none is imposed, and `deliverable_percent` rides on every
  delivery-plan CSV row.

Blocked share of imported tasks, shown beside the delivery
plan counts on the Deliver screen, its printable plan and every
plan CSV row:

- The share is blocked tasks over imported tasks, two
  decimals half-up, read from the same delivery plan rows the
  counts beside it print. Excluded tasks stay outside the
  numerator: they were set aside explicitly, not left
  unfinished. With nothing imported the share is undefined,
  never zero; zero blocked from imported tasks is a true
  0.00%. No blocked-share target is sourced, so none is
  imposed, and `blocked_percent` rides on every
  delivery-plan CSV row.

Median blocked tasks per recorded reason, shown beside the
delivery plan counts on the Deliver screen, its printable plan
and every plan CSV row (`median_blocked_per_reason`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each recorded blocked reason's blocked task
  count in the same delivery plan rows the counts beside it
  print, each such reason weighted equally. Deliverable and
  excluded tasks stay outside; a reason with no blocked task
  is not invented as a zero. With no blocked task at all the
  median is undefined, never zero, and no typical blocked
  count is imposed.


Median label-change decisions per batch, shown beside the
all-batch label-change decisions register on its printable
register and every register CSV
row (`median_label_change_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded label
  add/rename/remove decision count, each such batch weighted
  equally; batch names are unique, so counting by the printed
  name counts batches. A batch with no recorded decision is
  not in the register and is not invented as a zero. With no
  decision at all the median is undefined, never zero, and no
  typical decision count is applied.

Median label-change decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row:

- The values are each named actor's recorded label
  add/rename/remove decision count across batches, each such
  actor weighted equally; the median is the middle count, or
  the mean of the two middle counts for an even actor count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
  recorded actor stays outside, with no actor invented for it;
  an actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied.
  `median_all_label_change_decisions_per_actor` rides on every
  register CSV row.

Median adjudication decisions per batch, shown on the batch
screen beside the adjudication register links, the printable
across-batches register and every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded adjudication
  decision count (adjudicated and undone finals), each such
  batch weighted equally; batch names are unique, so counting
  by the printed name counts batches. A batch with no recorded
  decision is not in the register and is not invented as a
  zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied.
  `median_adjudication_decisions_per_batch` rides on every
  register CSV row.

Median adjudication decisions per actor across batches, shown
beside the all-batch adjudication decisions register counts on
its printable register and every register CSV
row (`median_all_adjudication_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded adjudication
  decision count across batches (adjudicated and undone
  finals), each such actor weighted equally. A decision with
  no recorded actor stays outside the median, with no actor
  invented for it, and an actor with no recorded decision is
  not invented as a zero. With no named actor at all the
  median is undefined, never zero, and no typical decision
  count is applied.

Median gold decisions per batch, shown beside the all-batch
gold decisions register counts on its printable register and
every register CSV row (`median_gold_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded gold
  added/imported/assigned/withdrawn/restored decision count,
  each such batch weighted equally; batch names are unique, so
  counting by the printed name counts batches. A batch with no
  recorded decision is not in the register and is not invented
  as a zero. With no decision at all the median is undefined,
  never zero, and no typical decision count is applied.

Median guideline decisions per batch, shown beside the printable
guideline decisions register counts and on every register CSV
row (`median_guideline_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded guideline
  version/acknowledgement correction, withdrawal, and restore
  decision count, each such batch weighted equally; batch names
  are unique, so counting by the printed name counts batches. A
  batch with no recorded guideline decision is not in the
  register and is not invented as a zero. With no decision at
  all the median is undefined, never zero, and no typical
  decision count is applied.

Median guideline decisions per actor across batches, shown beside
the printable guideline decisions register counts and on every
register CSV row (`median_all_guideline_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded guideline
  version/acknowledgement correction, withdrawal, and restore
  decision count across batches, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median, with no actor invented for it, and an actor with no
  recorded decision is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical decision count is applied.

Median final corrections per batch, shown beside the printable
final-corrections-across-batches register counts and on every
register CSV row (`median_final_corrections_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded final-correction
  count, each such batch weighted equally; batch names are
  unique, so counting by the printed name counts batches.
  Current, superseded, and withdrawn correction rows all count
  as recorded corrections. A batch with no recorded final
  correction is not in the register and is not invented as a
  zero. With no correction at all the median is undefined, never
  zero, and no typical correction count is applied.

Median final corrections per actor across batches, shown beside
the printable final-corrections-across-batches register counts
and on every register CSV
row (`median_all_final_corrections_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded final-correction
  count across batches, each such actor weighted equally.
  Current, superseded, and withdrawn correction rows all count
  as recorded corrections by their recorded corrector. A
  correction with no recorded actor stays outside the median,
  with no actor invented for it. An actor with no recorded
  correction is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical
  correction count is applied.
Median send-back decisions per batch, shown beside the
printable across-batches send-back decisions register counts
and on every register CSV row:

- The values are each named batch's recorded send-back and
  recall decision count, each such batch weighted equally;
  batch names are unique, so counting by the printed name
  counts batches. The median is the middle count, or the mean
  of the two middle counts for an even batch count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no recorded
  decision is not in the register and is not invented as a
  zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied.
  `median_send_back_decisions_per_batch` rides on every
  register CSV row.

Median exclusion decisions per batch, shown beside the
printable across-batches exclusion decisions register counts
and on every register CSV row:

- The values are each named batch's recorded exclusion and
  un-exclusion decision count, each such batch weighted
  equally; batch names are unique, so counting by the printed
  name counts batches. The median is the middle count, or the
  mean of the two middle counts for an even batch count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no recorded
  decision is not in the register and is not invented as a
  zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied.
  `median_exclusion_decisions_per_batch` rides on every
  register CSV row.

Median exclusion decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row:

- The values are each named actor's recorded exclusion and
  un-exclusion decision count across batches, each such actor
  weighted equally; the median is the middle count, or the
  mean of the two middle counts for an even actor count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
  recorded actor stays outside, with no actor invented for
  it; an actor with no recorded decision is not invented as
  a zero. With no named actor at all the median is undefined,
  never zero, and no typical decision count is applied.
  `median_all_exclusion_decisions_per_actor` rides on every
  register CSV row.

Median instruction-attachment decisions per batch, shown beside
the printable instruction-attachment decisions register counts
and on every register CSV
row (`median_instruction_attachment_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded instruction
  attach/detach decision count, each such batch weighted
  equally; batch names are unique, so counting by the printed
  name counts batches. A batch with no recorded
  instruction-attachment decision is not in the register and is
  not invented as a zero. With no decision at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median instruction-attachment decisions per actor across
batches, shown beside the printable instruction-attachment
decisions register counts and on every register CSV
row (`median_all_instruction_attachment_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded instruction
  attach/detach decision count across batches, each such actor
  weighted equally. A decision with no recorded actor stays
  outside the median, with no actor invented for it; an actor
  with no recorded decision is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical decision count is applied.

Median quality-bar decisions per batch, shown beside the
all-batch quality-bar decisions register counts on its printable
register and every register CSV
row (`median_quality_bar_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded quality-bar set and
  cleared decision count, each such batch weighted equally;
  batch names are unique, so counting by the printed name counts
  batches. A batch with no recorded decision is not in the
  register and is not invented as a zero. With no decision at
  all the median is undefined, never zero, and no typical
  decision count is applied. The bar itself stays the lead's own
  percent; no bar is invented.

Median review-sample decisions per batch, shown beside the
printable across-batches review-sample decisions register
counts and on every register CSV
row (`median_sample_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded review-sample
  draw/cancellation/restoration decision count, each such batch
  weighted equally; batch names are unique, so counting by the
  printed name counts batches. A batch with no recorded
  review-sample decision is not in the register and is not
  invented as a zero. With no decision at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median review-sample decisions per actor across batches,
shown beside the printable across-batches review-sample
decisions register and every register CSV row:

- The values are each named actor's recorded review-sample
  draw/cancellation/restoration decision count across
  batches, each such actor weighted equally; the median is
  the middle count, or the mean of the two middle counts for
  an even actor count (NIST/SEMATECH e-Handbook 1.3.5.1). A
  decision with no recorded actor stays outside, with no
  actor invented for it; an actor with no recorded decision
  is not invented as a zero. With no named actor at all the
  median is undefined, never zero, and no typical decision
  count is applied. `median_all_sample_decisions_per_actor`
  rides on every register CSV row.

Median reassignment decisions per batch, shown beside the
printable across-batches reassignment decisions register
counts and on every register CSV row:

- The values are each named batch's recorded reassignment and
  removal decision count, each such batch weighted equally;
  batch names are unique, so counting by the printed name
  counts batches. The median is the middle count, or the mean
  of the two middle counts for an even batch count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no recorded
  decision is not in the register and is not invented as a
  zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied.
  `median_reassignment_decisions_per_batch` rides on every
  register CSV row.

Median reassignment decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded reassignment and
  removal decision count across batches, each such actor
  weighted equally. A decision with no recorded actor stays
  outside, with no actor invented for it; an actor with no
  recorded decision is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical decision count is applied.
  `median_all_reassignment_decisions_per_actor` rides on every
  register CSV row.

Median review verdict decisions per batch, shown beside the
printable review verdict decisions register counts and on every
register CSV row (`median_review_verdict_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded review verdict
  recorded/cleared decision count, each such batch weighted
  equally; batch names are unique, so counting by the printed
  name counts batches. A batch with no recorded review verdict
  decision is not in the register and is not invented as a zero.
  With no decision at all the median is undefined, never zero,
  and no typical decision count is applied.

Median withdrawn-label decisions per batch, shown beside the
printable across-batches withdrawn-label decisions register
counts and on every register CSV row:

- The values are each named batch's recorded label withdrawal
  decision count, each such batch weighted equally; batch
  names are unique, so counting by the printed name counts
  batches. The median is the middle count, or the mean of the
  two middle counts for an even batch count (NIST/SEMATECH
  e-Handbook 1.3.5.1). A batch with no recorded decision is
  not in the register and is not invented as a zero. With no
  decision at all the median is undefined, never zero, and no
  typical decision count is applied.
  `median_withdrawn_label_decisions_per_batch` rides on every
  register CSV row.

Median rework-note decisions per batch, shown beside the
printable across-batches rework-note decisions register counts
and on every register CSV row:

- The values are each named batch's recorded rework-note edit
  decision count, each such batch weighted equally; batch names
  are unique, so counting by the printed name counts batches.
  The median is the middle count, or the mean of the two middle
  counts for an even batch count (NIST/SEMATECH e-Handbook
  1.3.5.1). A batch with no recorded decision is not in the
  register and is not invented as a zero. With no decision at
  all the median is undefined, never zero, and no typical
  decision count is applied.
  `median_rework_note_decisions_per_batch` rides on every
  register CSV row.

Median batch-identity decisions per batch, shown beside the
printable across-batches batch-identity decisions register
counts and on every register CSV
row (`median_batch_identity_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded rename/deletion
  decision count, each such batch weighted equally; batch
  names are unique, so counting by the printed name counts
  batches, and a deleted batch joins to no name, so its
  recorded detail names it. A batch with no recorded
  batch-identity decision is not in the register and is not
  invented as a zero. With no decision at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median backup decisions per actor, shown beside the printable
backup decisions register counts and on every register CSV
row (`median_backup_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded backup created and
  restored decision count, each such actor weighted equally. A
  decision with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded decision is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical decision count is applied.

Median quality gate decisions per batch, shown beside the
printable quality gate decisions register counts and on every
register CSV row (`median_quality_gate_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded quality gate
  correction/withdrawal/restore decision count, each such batch
  weighted equally; batch names are unique, so counting by the
  printed name counts batches. A batch with no recorded quality
  gate decision is not in the register and is not invented as a
  zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied. Every gate
  threshold stays the lead's own entered percent; no threshold
  is invented.

Median quality gate decisions per actor across batches, shown
beside the printable quality gate decisions register counts and
on every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded quality gate
  correction, withdrawal and restore decision count across
  batches, each such actor weighted equally. A decision with no
  recorded actor stays outside the median, with no actor
  invented for it; an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied. Every gate threshold stays the lead's own entered
  percent; no threshold is invented.
  `median_all_quality_gate_decisions_per_actor` rides on every
  register CSV row.

Median accepted singles per batch, shown beside the printable
across-batches accepted singles register counts and on every
register CSV row:

- The values are each named batch's currently accepted single
  count, each such batch weighted equally; batch names are
  unique, so counting by the printed name counts batches. The
  median is the middle count, or the mean of the two middle
  counts for an even batch count (NIST/SEMATECH e-Handbook
  1.3.5.1). A batch with no accepted single is not in the
  register and is not invented as a zero. With none at all the
  median is undefined, never zero, and no typical
  accepted-single count is applied.
  `median_accepted_singles_per_batch` rides on every register
  CSV row.

Median accepted singles per acceptor across batches, shown
beside the printable across-batches accepted singles register
counts and on every register CSV row:

- The values are each named acceptor's currently accepted
  single count across batches, each such acceptor weighted
  equally. The median is the middle count, or the mean of the
  two middle counts for an even acceptor count
  (NIST/SEMATECH e-Handbook 1.3.5.1). An accepted single with
  no recorded acceptor stays outside the median rather than
  being invented as a named acceptor. An acceptor with no
  accepted single in the register is not invented as a zero.
  With no named acceptor at all the median is undefined, never
  zero, and no typical accepted-single count is applied.
  `median_all_accepted_singles_per_acceptor` rides on every
  register CSV row.

Median calibration decisions per batch, shown beside the
printable calibration decisions register counts and on every
register CSV row:

- The values are each named batch's recorded calibration
  correction, withdrawal and restore decision count, each
  such batch weighted equally; batch names are unique, so
  counting by the printed name counts batches. The median is
  the middle count, or the mean of the two middle counts for
  an even batch count (NIST/SEMATECH e-Handbook 1.3.5.1). A
  batch with no recorded decision is not in the register and
  is not invented as a zero. With no decision at all the
  median is undefined, never zero, and no typical decision
  count is applied.
  `median_calibration_decisions_per_batch` rides on every
  register CSV row.

Median calibration decisions per actor across batches, shown
beside the printable calibration decisions register counts and
on every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded calibration
  correction, withdrawal and restore decision count across
  batches, each such actor weighted equally. A decision with
  no recorded actor stays outside the median, with no actor
  invented for it; an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median
  is undefined, never zero, and no typical decision count is
  applied.
  `median_all_calibration_decisions_per_actor` rides on every
  register CSV row.

Median gold tasks per batch, shown beside the printable
across-batches gold tasks register counts and on every register
CSV row (`median_gold_tasks_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's gold-task count in the
  register, each such batch weighted equally; batch names are
  unique, so counting by the printed name counts batches. A
  batch with no gold task is not in the register and is not
  invented as a zero. With no gold task at all the median is
  undefined, never zero, and no typical gold-task count is
  applied.

Median answered per gold task across batches, shown beside the
printable across-batches gold tasks register counts and on every
register CSV row (`median_all_answered_per_gold_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each gold task's answered count in the
  register across batches, active or withdrawn, each such gold
  task weighted equally. A gold task nobody answered counts
  its recorded zero. With no gold task at all the median is
  undefined, never zero, and no typical answered count is
  applied.

Median answered per gold task in one batch, shown beside the
printable gold tasks register counts and on every register CSV
row (`median_answered_per_gold_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each gold task's answered count in that
  batch's register, active or withdrawn, each such gold task
  weighted equally. A gold task nobody answered counts its
  recorded zero. With no gold task at all the median is
  undefined, never zero, and no typical answered count is
  applied.

Median correct per gold task, shown beside the printable
gold tasks register counts for one batch and on every register
CSV row (`median_correct_per_gold_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value
  (mean of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each gold task's correct count in the
  register for that batch, active or withdrawn, each such gold
  task weighted equally. A gold task nobody answered correctly
  counts its recorded zero. With no gold task at all the median
  is undefined, never zero, and no typical correct count is
  applied.

Median training decisions per actor, shown beside the printable
training decisions register counts and on every register CSV
row (`median_training_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded training creation,
  cancellation, reopening, and completion decision count, each
  such actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a named
  actor, and an actor with no recorded decision is not invented
  as a zero. With no named actor at all the median is undefined,
  never zero, and no typical decision count is applied.

Median name swaps per recorded actor, shown beside the
printable labeler name swaps register counts and on every
register CSV row:

- The values are each recorded actor's recorded name swap
  count, each such actor weighted equally. The median is the
  middle count, or the mean of the two middle counts for an
  even actor count (NIST/SEMATECH e-Handbook 1.3.5.1). A swap
  with no actor recorded stays in the register but is not
  grouped under an invented actor. With no recorded actor at
  all the median is undefined, never zero, and no typical
  swap count is applied. `median_name_swaps_per_actor` rides
  on every register CSV row.

Median quiz decisions per actor, shown beside the printable
quiz decisions register counts and on every register CSV
row (`median_quiz_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded quiz created,
  attempt, withdrawn, and restored decision count, each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median
  is undefined, never zero, and no typical decision count is
  applied.

Median client feedback decisions per batch, shown beside the
printable client feedback decisions register counts and on every
register CSV row:

- The values are each named batch's recorded client feedback
  correction, withdrawal and restore decision count, each such
  batch weighted equally; batch names are unique, so counting
  by the printed name counts batches. The median is the middle
  count, or the mean of the two middle counts for an even batch
  count (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no
  recorded decision is not in the register and is not invented
  as a zero. With no decision at all the median is undefined,
  never zero, and no typical decision count is applied.
  `median_client_feedback_decisions_per_batch` rides on every
  register CSV row.

Median client feedback decisions per actor across batches, shown
beside the printable client feedback decisions register counts
and on every register CSV row:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded client feedback
  correction, withdrawal and restore decision count across
  batches, each such actor weighted equally. A decision with no
  recorded actor stays outside the median, with no actor
  invented for it; an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied. `median_all_client_feedback_decisions_per_actor`
  rides on every register CSV row.

Median delivery checklist decisions per batch, shown beside the
printable delivery checklist decisions register counts and on
every register CSV
row (`median_delivery_checklist_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded delivery checklist
  correction, withdrawal, and restore decision count, each such
  batch weighted equally; batch names are unique, so counting by
  the printed name counts batches. A batch with no recorded
  delivery checklist decision is not in the register and is not
  invented as a zero. With no decision at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median delivery checklist decisions per actor across batches,
shown beside the printable delivery checklist decisions register
counts and on every register CSV
row (`median_all_delivery_checklist_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded delivery checklist
  correction, withdrawal, and restore decision count across
  batches, each such actor weighted equally. A decision with no
  recorded actor stays outside the median, with no actor invented
  for it. An actor with no recorded decision is not invented as
  a zero. With no named actor at all the median is undefined,
  never zero, and no typical decision count is applied.

Median pattern-cause decisions per actor, shown beside the
printable pattern-cause decisions register counts and on every
register CSV row (`median_cause_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded pattern-cause
  recording and clearing decision count, each such actor
  weighted equally. A decision with no recorded actor stays
  outside the median rather than being invented as a named
  actor, and an actor with no recorded decision is not invented
  as a zero. With no named actor at all the median is undefined,
  never zero, and no typical decision count is applied.

Median handover decisions per actor, shown beside the printable
handover decisions register counts and on every register CSV
row (`median_handover_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded handover creation
  and withdrawal decision count, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied.

Median delivery versions per batch, shown beside the printable
deliveries across batches register counts and on every register
CSV row (`median_delivery_versions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's frozen delivery-version
  count in the register, each such batch weighted equally. A
  batch never delivered is not in the register and is not
  invented as a zero. With no delivery version at all the
  median is undefined, never zero, and no typical version
  count is applied.

Median delivery versions per creator across batches, shown
beside the printable deliveries across batches register counts
and on every register CSV
row (`median_all_delivery_versions_per_creator`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named creator's frozen delivery-version
  count across batches in the register, each such creator
  weighted equally. A version with no recorded creator, or a
  blank one, stays outside the median with no creator invented
  for it, and a creator with no version in the register is not
  invented as a zero. With no named creator at all the median
  is undefined, never zero, and no typical version count is
  applied.

Median item-note decisions per actor, shown beside the
printable item-note decisions register counts and on every
register CSV row:

- The values are each named actor's recorded item-note written,
  answered, reopened, withdrawn and restored decision count,
  each such actor weighted equally. The median is the middle
  count, or the mean of the two middle counts for an even actor
  count (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
  recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  decision is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical
  decision count is applied.
  `median_item_note_decisions_per_actor` rides on every
  register CSV row.

Median wage statement decisions per actor, shown beside the
printable wage statement decisions register counts and on every
register CSV row (`median_wage_statement_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded wage statement
  created, cancelled, and restored decision count, each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median
  is undefined, never zero, and no typical decision count is
  applied.

Median span review decisions per batch, shown beside the
printable span review decisions register counts and on every
register CSV row (`median_span_review_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded span review
  correction, withdrawal, and restore decision count, each such
  batch weighted equally; batch names are unique, so counting by
  the printed name counts batches. A batch with no recorded span
  review decision is not in the register and is not invented as
  a zero. With no decision at all the median is undefined, never
  zero, and no typical decision count is applied.

Median span review decisions per actor across batches, shown
beside the printable span review decisions register counts and on
every register CSV
row (`median_all_span_review_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded span review
  correction, withdrawal, and restore decision count across
  batches, each such actor weighted equally. A decision with no
  recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  decision is not invented as a zero. With no named actor at all
  the median is undefined, never zero, and no typical decision
  count is applied.

Median standing labeler merges per kept labeler, shown beside
the printable labeler merges register counts and on every
register CSV
row (`median_standing_labeler_merges_per_kept_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each kept labeler's standing merge count, for
  each kept labeler named by a standing merge in the register,
  each such kept labeler weighted equally. An undone merge
  stays outside the median, and a kept labeler with no standing
  merge is not invented as a zero. With no standing merge at
  all the median is undefined, never zero, and no typical merge
  count is applied.

Median labeler merge decisions per actor, shown beside the
printable labeler merge decisions register counts and on every
register CSV row (`median_labeler_merge_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded labeler merge and
  merge-undo decision count, each such actor weighted equally.
  A decision with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded decision is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical decision count is applied.

Median review turnaround decisions per batch, shown beside the
printable review turnaround decisions register counts and on
every register CSV row:

- The values are each named batch's recorded review turnaround
  correction, withdrawal and restore decision count, each such
  batch weighted equally; batch names are unique, so counting
  by the printed name counts batches. The median is the middle
  count, or the mean of the two middle counts for an even batch
  count (NIST/SEMATECH e-Handbook 1.3.5.1). A batch with no
  recorded decision is not in the register and is not invented
  as a zero, and a decision whose batch is no longer named
  stays outside rather than being gathered under an invented
  batch. With no named batch at all the median is undefined,
  never zero, and no typical decision count is applied.
  `median_review_sla_decisions_per_batch` rides on every
  register CSV row.

Median review turnaround decisions per actor across batches,
shown beside the printable review turnaround decisions register
counts and on every register CSV
row (`median_all_review_sla_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded review turnaround
  correction, withdrawal and restore decision count across
  batches, each such actor weighted equally. A decision with no
  recorded actor, or a blank one, stays outside the median
  rather than being invented as a named actor, and an actor with
  no recorded decision is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical decision count is applied.

Median wage entry decisions per actor, shown beside the
printable wage entry decisions register counts and on every
register CSV row (`median_wage_entry_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded wage entry added,
  corrected, cancelled, and restored decision count, each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median
  is undefined, never zero, and no typical decision count is
  applied.

Median instruction decisions per actor, shown beside the
printable instruction decisions register counts and on every
register CSV row (`median_instruction_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded set-creation,
  version-addition, activation, and withdrawal decision count,
  each such actor weighted equally. A decision with no recorded
  actor stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median cause-category changes per actor, shown beside the
printable cause-category changes register counts and on every
register CSV row (`median_cause_category_changes_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded cause-category
  renamed and removed change count, each such actor weighted
  equally. A change with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded change is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical change count is applied.

Median rework queue decisions per batch, shown beside the
printable rework queue decisions register counts and on every
register CSV row (`median_rework_queue_decisions_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded rework queue
  correction, withdrawal, and restore decision count, each such
  batch weighted equally; batch names are unique, so counting
  by the printed name counts batches. A batch with no recorded
  rework queue decision is not in the register and is not
  invented as a zero. With no decision at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median rework queue decisions per actor across batches, shown
beside the printable rework queue decisions register counts
and on every register CSV
row (`median_all_rework_queue_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded rework queue
  correction, withdrawal, and restore decision count across
  batches, each such actor weighted equally. A decision with
  no recorded actor, or a blank one, stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded decision is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical decision count is applied.

Median year-archive decisions per actor, shown beside the
printable year-archive decisions register counts and on every
register CSV row (`median_year_archive_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded year archived,
  retention changed, restore drill, and year deleted decision
  count, each such actor weighted equally. A decision with no
  recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  decision is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical
  decision count is applied.

Median labeler status decisions per actor, shown beside the
printable labeler departures and reactivations register counts
and on every register CSV
row (`median_labeler_status_decisions_per_actor`):


- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded labeler departure
  and reactivation decision count, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied.

Median month corrections per actor, shown beside the printable
month corrections register counts and on every register CSV
row (`median_month_corrections_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded correction count
  in the chosen period, each such actor weighted equally.
  Current and withdrawn corrections both count. A correction
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no
  correction in the period is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical correction count is applied.

Median project history entries per actor, shown beside the
printable project history register counts and on every register
CSV row (`median_project_history_entries_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded project history
  entry count, each such actor weighted equally. An entry with
  no recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  entry is not invented as a zero. With no named actor at all
  the median is undefined, never zero, and no typical entry
  count is applied.

Median sample cancellation and restoration decisions per actor,
shown beside the printable sample cancellations and restorations
register counts and on every register CSV
row (`median_sample_cancellation_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded sample cancellation
  and restoration decision count in the batch, each such actor
  weighted equally. A decision with no recorded actor stays
  outside the median rather than being invented as a named
  actor, and an actor with no recorded decision is not invented
  as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median gold events per actor, shown beside the printable gold
events register counts for one batch and on every register CSV
row (`median_gold_events_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded gold added,
  imported, assigned, withdrawn, and restored event count in
  that batch, each such actor weighted equally. An event with
  no recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  gold event is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical gold
  event count is applied.

Median sample draws per actor, shown beside the printable
sample draws register counts and on every register CSV
row (`median_sample_draws_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded review sample
  draw count in the batch, each such actor weighted equally.
  A draw with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded draw is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical draw count is applied.

Median label set changes per actor, shown beside the printable
label set register counts for one batch and on every register
CSV row:

- The values are each named actor's recorded label set change
  count in that batch (label added, renamed, removed), each
  such actor weighted equally. The median is the middle count,
  or the mean of the two middle counts for an even actor count
  (NIST/SEMATECH e-Handbook 1.3.5.1). A change with no recorded
  actor stays outside the median rather than being invented as
  a named actor, and an actor with no recorded change is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical change count is
  applied. `median_label_set_changes_per_actor` rides on every
  register CSV row.

Median recalled send-backs per actor, shown beside the printable
recalled send-backs register counts and on every register CSV
row (`median_recalled_send_backs_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded send-back recall
  count in the batch, each such actor weighted equally. A recall
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no recorded
  recall is not invented as a zero. With no named actor at all
  the median is undefined, never zero, and no typical recall
  count is applied.

Median events per actor, shown beside the printable event log
across batches register counts and on every register CSV
row (`median_events_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded event count in the
  log across batches, each such actor weighted equally. An
  event with no recorded actor stays outside the median rather
  than being invented as a named actor, and an actor with no
  recorded event is not invented as a zero. With no named actor
  at all the median is undefined, never zero, and no typical
  event count is applied.

Median events per batch, shown beside the printable event log
across batches register counts and on every register CSV
row (`median_events_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's recorded event count in the
  log across batches, each such batch weighted equally. An
  event recorded with no batch stays outside the median rather
  than being invented as a named batch, and a batch with no
  recorded event is not invented as a zero. With no named batch
  at all the median is undefined, never zero, and no typical
  event count is applied.

Median previous answers per labeler, shown beside the printable
previous answers register count for one batch and on every
register CSV row (`median_previous_answers_per_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named labeler's recorded previous-answer
  count in that batch (an answer replaced by a later
  submission), each such labeler weighted equally. A previous
  answer with no recorded labeler name stays outside the median
  rather than being invented as a named labeler, and a labeler
  with no recorded previous answer is not invented as a zero.
  With no named labeler at all the median is undefined, never
  zero, and no typical previous-answer count is applied.

Median adjudications per actor, shown beside the printable
adjudications register counts for one batch and on every
register CSV row (`median_adjudications_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded adjudication
  count in that batch, each such actor weighted equally. A
  decision with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded adjudication is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical adjudication count is applied.

Median send-backs per actor, shown beside the printable
send-backs register counts and on every register CSV
row (`median_send_backs_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded send-back count in
  the batch, each such actor weighted equally. A send-back with
  no recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  send-back is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical
  send-back count is applied.

Median cleared verdicts per actor, shown beside the printable
cleared review verdicts register counts and on every register
CSV row (`median_cleared_verdicts_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded cleared review
  verdict count in the batch, each such actor weighted
  equally. A clear with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded clear is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical clear count is applied.

Median acceptance decisions per actor, shown beside the printable
acceptance decisions register counts for one batch and on every
register CSV row (`median_acceptance_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded acceptance count in
  that batch, each such actor weighted equally. A decision with
  no recorded actor stays outside the median rather than being
  invented as a named actor, and an actor with no recorded
  acceptance is not invented as a zero. With no named actor at
  all the median is undefined, never zero, and no typical
  acceptance count is applied.

Median exclusion events per actor, shown beside the printable
task exclusions register counts for one batch and on every
register CSV row (`median_exclusion_events_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded task excluded and
  task un-excluded event count in that batch, each such actor
  weighted equally. An event with no recorded actor stays
  outside the median rather than being invented as a named
  actor, and an actor with no recorded exclusion event is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical exclusion event count
  is applied.

Median reassigned assignments per actor, shown beside the
printable reassigned assignments register counts for one batch
and on every register CSV
row (`median_reassigned_assignments_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded reassignment count
  in the batch, each such actor weighted equally. A
  reassignment with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded reassignment is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical reassignment count is applied.

Median restored gold tasks per actor, shown beside the printable
restored gold tasks register counts for one batch and on every
register CSV row (`median_restored_gold_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded gold-task restore
  count in that batch, each such actor weighted equally. A
  restore with no recorded actor stays outside the median rather
  than being invented as a named actor, and an actor with no
  recorded restore is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical restore count is applied.

Median review verdicts per actor, shown beside the printable
review verdicts register count for one batch and on every
register CSV row (`median_review_verdicts_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded review verdict
  count in that batch, each such actor weighted equally. A
  verdict with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded verdict is not invented as a zero. With no
  named actor at all the median is undefined, never zero, and
  no typical verdict count is applied.

Median withdrawn labels per actor, shown beside the printable
withdrawn labels register counts and on every register CSV
row (`median_withdrawn_labels_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded label withdrawal
  count in the batch, each such actor weighted equally. A
  withdrawal with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded withdrawal is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical withdrawal count is applied.

Median accepted singles per acceptor, shown beside the printable
accepted singles register counts for one batch and on every
register CSV row (`median_accepted_singles_per_acceptor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named acceptor's currently accepted single
  count in that batch, each such acceptor weighted equally. An
  accepted single with no recorded acceptor stays outside the
  median rather than being invented as a named acceptor, and an
  acceptor with no accepted single in the batch is not invented
  as a zero. With no named acceptor at all the median is
  undefined, never zero, and no typical accepted-single count
  is applied.

Median final corrections per actor, shown beside the printable
final corrections register counts for one batch and on every
register CSV row (`median_final_corrections_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded final-correction
  count in that batch, each such actor weighted equally. A
  correction with no recorded actor stays outside the median
  rather than being invented as a named actor, and an actor
  with no recorded correction is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical correction count is applied.

Median instruction-history events per actor, shown beside the
printable instructions history register counts for one batch and
on every register CSV
row (`median_instruction_history_events_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded instruction attach
  and detach event count in that batch, each such actor weighted
  equally. An event with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded instruction-history event is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical event count is applied.

Median undone adjudications per actor, shown beside the printable
undone adjudications register counts and on every register CSV
row (`median_undone_adjudications_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded adjudication undo
  count in the batch, each such actor weighted equally. An undo
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no recorded
  undo is not invented as a zero. With no named actor at all the
  median is undefined, never zero, and no typical undo count is
  applied.

Median archive decisions per actor, shown beside the printable
archive decisions register counts for one batch and on every
register CSV row (`median_archive_history_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded archive/restore
  decision count in that batch, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied.

Median rework note edits per actor, shown beside the printable
rework note edits register counts for one batch and on every
register CSV row (`median_rework_note_edits_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded rework note edit
  count in that batch, each such actor weighted equally. An
  edit with no recorded actor stays outside the median rather
  than being invented as a named actor, and an actor with no
  recorded edit is not invented as a zero. With no named actor
  at all the median is undefined, never zero, and no typical
  rework note edit count is applied.

Median undone acceptances per actor, shown beside the printable
undone acceptances register counts for one batch and on every
register CSV row (`median_undone_acceptances_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded undone-acceptance
  count in that batch, each such actor weighted equally. An
  undo with no recorded actor stays outside the median rather
  than being invented as a named actor, and an actor with no
  recorded undo is not invented as a zero. With no named actor
  at all the median is undefined, never zero, and no typical
  undone-acceptance count is applied.

Median quality-bar decisions per actor, shown beside the printable
quality bar register counts for one batch and on every register
CSV row (`median_quality_bar_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded quality-bar set and
  cleared decision count in that batch, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied. The quality
  bar itself stays the lead's own percent; no bar is invented.

Median gold decisions per actor across batches, shown beside the
all-batch gold decisions register counts on its printable
register and every register CSV
row (`median_all_gold_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded gold
  added/imported/assigned/withdrawn/restored decision count
  across batches, each such actor weighted equally. A decision
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no recorded
  decision is not invented as a zero. With no named actor at all
  the median is undefined, never zero, and no typical decision
  count is applied.

Median send-back decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row (`median_all_send_back_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded send-back decision
  count across batches (send-backs and recalls), each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median assignments per labeler across batches, shown beside the
printable assignments-across-batches register counts and on
every register CSV row (`median_all_assignments_per_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named labeler's assignment count in the
  register across batches, each such labeler weighted equally.
  A labeler holding no assignment in the register is not
  invented as a zero. With no assignment at all the median is
  undefined, never zero, and no typical assignment count is
  applied.

Median assignments per batch across batches, shown beside the
printable assignments-across-batches register counts and on
every register CSV row (`median_all_assignments_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's assignment count in the
  register across batches, each such batch weighted equally.
  A batch holding no assignment in the register is not
  invented as a zero. With no assignment at all the median is
  undefined, never zero, and no typical assignment count is
  applied.

Median archive decisions per actor across batches, shown beside
the all-batch batch-archive decisions register counts on its
printable register and every register CSV
row (`median_all_archive_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded batch
  archived/restored decision count across batches, each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median review verdict decisions per actor across batches, shown
beside the all-batch review verdict decisions register counts on
its printable register and every register CSV
row (`median_all_review_verdict_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded review verdict
  decision count across batches (recorded and cleared
  verdicts), each such actor weighted equally. A decision with
  no recorded actor stays outside the median, with no actor
  invented for it, and an actor with no recorded decision is
  not invented as a zero. With no named actor at all the
  median is undefined, never zero, and no typical decision
  count is applied.

Median assignments per labeler in one batch, shown beside the
printable batch assignments register and every register CSV
row (`median_batch_assignments_per_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named labeler's assignment count in the
  batch, each such labeler weighted equally. A labeler holding
  no assignment in the batch is not invented as a zero. With no
  assignment at all the median is undefined, never zero, and no
  typical assignment count is applied.

Median assignments per task in one batch, shown beside the
printable batch assignments register and every register CSV
row (`median_batch_assignments_per_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named task's assignment count in the
  batch, each such task weighted equally. A task holding
  no assignment in the batch is not invented as a zero. With no
  assignment at all the median is undefined, never zero, and no
  typical assignment count is applied.

Median quality-bar decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row (`median_all_quality_bar_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded quality-bar
  decision count across batches (sets and clears), each such
  actor weighted equally. A decision with no recorded actor
  stays outside the median rather than being invented as a
  named actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median is
  undefined, never zero, and no typical decision count is
  applied.

Median withdrawn-label decisions per actor across batches, shown
beside the printable across-batches withdrawn-label decisions
register counts and on every register CSV
row (`median_all_withdrawn_label_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (the
  mean of the two middle values for an even count).
- The values are each named actor's recorded withdrawn-label
  decision count across batches, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median, with no actor invented for it; an actor with no
  recorded decision is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical decision count is applied.

Median rework-note decisions per actor across batches, shown
beside the printable rework-note decisions register counts and
on every register CSV
row (`median_all_rework_note_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded rework-note
  decision count across batches, each such actor weighted
  equally. A decision with no recorded actor stays outside the
  median rather than being invented as a named actor, and an
  actor with no recorded decision is not invented as a zero.
  With no named actor at all the median is undefined, never
  zero, and no typical decision count is applied.

Median batch-identity decisions per actor across batches, shown
beside the printable across-batches register and every register
CSV row (`median_all_batch_identity_decisions_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded batch rename and
  deletion decision count across batches, each such actor
  weighted equally. A decision with no recorded actor stays
  outside the median rather than being invented as a named
  actor, and an actor with no recorded decision is not
  invented as a zero. With no named actor at all the median
  is undefined, never zero, and no typical decision count is
  applied.

Median blocking disagreements per batch in the printable
adjudication aging register across batches, shown beside the
blocking count and on every register CSV
row (`median_all_blocking_per_batch`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named batch's blocking disagreement
  count in the register, each such batch weighted equally
  (batch names are unique, so counting by the printed name
  counts batches). A batch with no blocking disagreement is
  not in the register and is not invented as a zero. With
  nothing blocking at all the median is undefined, never
  zero, and no typical blocking count is applied.

Median open handover items per named owner, shown beside the
printable open handover items register counts and on every
register CSV row (`median_open_items_per_owner`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named owner's still-open item count over
  standing handovers, each such owner weighted equally. Done
  and withdrawn items and withdrawn handovers stay outside the
  median, an item with no named owner stays outside rather than
  being invented as a named owner, and an owner with no open
  item is not invented as a zero. With no named owner at all
  the median is undefined, never zero, and no typical open-item
  count is applied.

Median imported tasks per named project in the chosen period,
shown beside the printable month project split and every split
CSV row (`median_month_imported_per_project`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named project's imported task count in
  the chosen period's split, each such project weighted
  equally. The Unassigned and Total rows stay outside the
  median, and a named project with no batch in the period is
  not invented as a zero. With no named project at all the
  median is undefined, never zero, and no typical imported
  count is applied.

Median month assignments per labeler, shown beside the
printable month labelers sheet count and on every sheet CSV
row (`median_month_assignments_per_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each labeler row's assignment count in the
  chosen period, each such labeler weighted equally. A labeler
  row recorded with no assignments counts its recorded zero,
  and a labeler with no row in the period is not invented as a
  zero. With no labeler row at all the median is undefined,
  never zero, and no typical assignment count is applied.

Median task events per actor, shown beside the printable task
history event count and on every history CSV
row (`median_task_events_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded event count on
  this one task, each such actor weighted equally. An event
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no
  recorded event on this task is not invented as a zero. With
  no named actor at all the median is undefined, never zero,
  and no typical event count is applied.

Median project changes per actor for one batch, shown beside the
printable batch project sheet change count and on every sheet CSV
row (`median_batch_project_changes_per_actor`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named actor's recorded project-change count
  on that one batch, each such actor weighted equally. A change
  with no recorded actor stays outside the median rather than
  being invented as a named actor, and an actor with no recorded
  change on the batch is not invented as a zero. With no named
  actor at all the median is undefined, never zero, and no
  typical change count is applied.

Median recorded renames per named renamer in one batch, shown
beside the printable batch name history counts and on every
register CSV row (`median_renames_per_renamer`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named renamer's recorded rename count in
  that batch's name history, each such renamer weighted
  equally. A rename with no recorded renamer stays outside the
  median rather than being invented as a named renamer, and a
  renamer with no recorded rename is not invented as a zero.
  With no named renamer at all the median is undefined, never
  zero, and no typical rename count is applied.

Median compared tasks per labeler pair in the month pooled
agreement, shown beside the printable month pooled sheet and
every pooled CSV row (`median_month_pooled_compared_per_pair`),
each row carrying its own answer set's median:

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each labeler pair's compared task count in one
  answer set (original or current) of the chosen period's pooled
  agreement, each such pair weighted equally. A pair with no
  compared task is not in the register and is not invented as a
  zero. With no pair at all in an answer set the median is
  undefined, never zero, and no typical compared count is
  applied.


Median answered per active gold task in one batch, shown beside
the printable gold tasks register counts and on every register
CSV row (`median_gold_answered_per_active_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each active gold task's answered count in
  this batch, each such task weighted equally. A withdrawn
  gold task stays listed and stays outside the median, and an
  active gold task nobody answered counts its recorded zero.
  With no active gold task at all the median is undefined,
  never zero, and no typical answered count is applied.


Median assignments per cited instruction version in one batch,
shown beside the printable batch instructions citation counts
and on every batch instructions CSV
row (`median_assignments_per_cited_version`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each cited version's assignment count in the
  batch, each such version weighted equally. A version no
  assignment cites stays outside the median rather than being
  invented as a zero. With no cited version at all the median
  is undefined, never zero, and no typical assignment count is
  applied.

Median assigned per gold task in one batch, shown beside the
printable gold tasks register counts and on every register CSV
row (`median_assigned_per_gold_task`):
Median open assignments per active labeler, shown beside the
Labelers screen and printable roster counts and on every roster
CSV row (`median_open_assignments_per_active_labeler`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each gold task's assigned count in that
  batch's register, active or withdrawn, each such gold task
  weighted equally. A gold task assigned to nobody counts its
  recorded zero. With no gold task at all the median is
  undefined, never zero, and no typical assigned count is
  applied.

Median versions per instruction set, shown beside the
Instructions screen counts, the printable labeling instructions
sheet counts and on every Instructions CSV
row (`median_versions_per_instruction_set`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each instruction set's recorded version count,
  each set weighted equally and every recorded version counted
  whatever its status, read from the same sets the screen,
  printable sheet and CSV read. With no instruction set at all
  the median is undefined, never zero, and no typical version
  count is applied.

Median active projects per creator, shown beside the projects
screen, printable projects sheet and every projects CSV
row (`median_active_projects_per_creator`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each named creator's active project count,
  each such creator weighted equally. Merged and withdrawn
  projects stay outside the median, and a creator with no
  active project is not invented as a zero. With no active
  project at all the median is undefined, never zero, and no
  typical project count is applied.

Median hourly rate of one wage statement's active entries, shown
beside the total on the statement screen and printable statement
and on every accountant CSV entry and total
row (`median_hourly_rate`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each active entry's recorded hourly rate in
  the statement's declared currency, each such entry weighted
  equally, exact Decimal at any typed length. Cancelled entries
  stay outside the median, a labeler with no entry is not
  invented, and with no active entry the median is undefined,
  never zero, and no typical rate is applied.
- The values are each active labeler's open assignment count,
  pending or rework as on the roster, each such labeler
  weighted equally. An active labeler with no open work counts
  its recorded zero, and a labeler recorded as left stays
  outside the median. With no active labeler at all the median
  is undefined, never zero, and no typical open workload is
  applied.

Median compared tasks per labeler pair on batch compare, shown
beside the pair count on each side of the compare screen and
printable comparison and on every comparison CSV
row (`median_compare_compared_per_pair`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each compared pair's compared-task count in
  that batch, each such pair weighted equally. A pair that
  never compared is not invented as a zero. With no compared
  pair at all the median is undefined, never zero, a difference
  against an undefined side is undefined too, and no typical
  compared count is applied.

Median wage corrections per corrected entry, shown beside the
printable wage corrections register counts and on every
register CSV row (`median_wage_corrections_per_entry`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each corrected entry's correction count in
  the statement, each such entry weighted equally. An entry
  nobody corrected is not in the register and is not invented
  as a zero. With no correction at all the median is
  undefined, never zero, and no typical correction count is
  applied.

Median removed assignments per task, shown beside the removed
assignments total on the batch screen, its printable register and
every register CSV row (`median_removed_assignments_per_task`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each task's recorded removal count in the batch,
  each task with a recorded removal weighted equally, exact
  Fraction. A task with no recorded removal stays outside rather
  than being invented as a zero, a removal with no task id is
  excluded, and with no removals at all the median is undefined,
  never zero, and no typical removal count is applied.

Median deleted batches per recorded detail, shown beside the
home screen and printable deleted batches register counts and on
every register CSV
row (`median_deleted_batches_per_recorded_detail`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each distinct recorded detail's deletion count
  in the register, each such detail weighted equally. A standing
  batch is outside the register and is not invented as a zero,
  and a deletion with no recorded detail is excluded. With no
  recorded detail at all the median is undefined, never zero,
  and no typical deletion count is applied.

Median annotations per submitted assignment, shown beside the
single-task assignment counts on the task screen and printable
sheet and on every task CSV
row (`median_annotations_per_submitted_assignment`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each submitted assignment's current annotation
  count on that task, each such assignment weighted equally. A
  pending or withdrawn assignment is not invented as a zero.
  With no submitted assignment the median is undefined, never
  zero, and no typical annotation count is applied.

Median delivered tasks per delivered file, shown beside the
version and file counts on the delivery-note screen and printed
note and on every delivery-note CSV
row (`median_delivered_tasks_per_file`):

- NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
  "Measures of Location", the median as the middle value (mean
  of the two middle values for an even count):
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
- The values are each delivered file's recorded delivered count
  in the note, each file weighted equally; counts are per file
  and never summed across formats. With no delivered file the
  median is undefined, never zero, and no typical file size is
  applied.

Sources: the verified references are collected in
[sources.md](sources.md) — this page.
