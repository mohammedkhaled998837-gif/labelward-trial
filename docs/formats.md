## Formats and measures, with their sources

This page explains the file formats and measures the program reads
and writes, with a short source note beside each rule.

Verified references are in [docs/sources.md](sources.md); the
short version, next to each rule:

- Label Studio JSON import/export — tasks with `data`, annotations
  with `completed_by` (a user ID number), `was_cancelled`, and
  `result[]`: <https://labelstud.io/guide/export.html> and
  <https://labelstud.io/guide/task_format.html>. Image boxes are
  percentages of the image size; a percent box past 100 is rejected
  by name, never clamped. A single task object (the documentation
  example's shape) is read as one task and said so; a `result_count`
  that disagrees with the actual `result[]` is named and the actual
  results are counted; predictions are set aside and counted, never
  treated as labeler work, and a `predictions` value that is not a
  list is refused by name with its record number, never dropped
  uncounted; drafts are set aside and counted the same way, never
  treated as labeler labels, and a `drafts` value that is not a
  list is refused by name with its record number; a predictions or
  drafts entry that is not an object is refused the same way,
  naming the entry and its typed value, instead of being counted
  as a set-aside prediction or draft nobody wrote, and entries
  are counted set aside only for records that import. A
  `ground_truth: true` annotation is a reference answer, set aside
  with a warning naming it and never counted as a label (its
  creator needs no labeler name), and a present `ground_truth`
  that is not the JSON boolean is refused by name with its typed
  value. An annotation's `task` link is read as
  written the same way: a present link that is not a usable id, or
  that names a different task than the record it sits in, rejects
  that annotation naming the written link or its `U+XXXX` code,
  instead of being counted on a task it does not name; absent,
  null, and matching links import as before. Extra fields on an
  annotation beyond the ones the batch stores are read the same
  way: a control character (except tab or a line break) in an
  extra field name or string value, nested included, rejects
  that annotation naming the field path and the `U+XXXX` code,
  while clean non-null extra fields import as before and are
  named in one summary warning as set aside — a delivery writes
  none of them — and absent or null extras import with no
  warning. The published example is a test fixture
  (see [fixtures/real/README.md](../fixtures/real/README.md)); its
  page states no example license, flagged plainly there.
- COCO JSON — `images[]`, `annotations[]` with `bbox` as
  `[x, y, width, height]` in pixels from the top-left corner,
  `categories[]`: <https://cocodataset.org/dataset/format-data.htm>.
  COCO has no annotator field, so you name who made the existing boxes
  at import. Whether two boxes count as "the same box" has no single
  source, so boxes are shown side by side without claiming a match.
  `coco_url`/`flickr_url`, RLE `segmentation` with `iscrowd`, and the
  given `area` (segmentation area, not always width × height) are
  carried as given into delivery. A present `segmentation` is read
  as written: polygon coordinates must be finite numbers in x/y
  pairs for at least 3 points, and RLE must carry exactly `counts`
  (compressed string, or whole numbers not negative) and `size`
  [height, width] positive whole numbers; anything else rejects the
  annotation naming the segmentation fault, and nothing unchecked
  is stored. The test excerpt is verbatim COCO
  2017 annotations, © COCO Consortium, CC BY 4.0
  (<https://cocodataset.org/dataset/termsofuse.htm>), metadata only,
  no image files (see [fixtures/real/README.md](../fixtures/real/README.md)).
- Cohen's kappa — κ = (p_o − p_e) / (1 − p_e), p_e from each
  labeler's own label frequencies. Cohen, J. (1960),
  <https://doi.org/10.1177/001316446002000104>. Published worked
  example checked in the tests: κ = 0.6875
  (<https://scikit-learn.org/1.7/modules/generated/sklearn.metrics.cohen_kappa_score.html>).
- Fleiss' kappa — κ = (P̄ − P_e) / (1 − P_e) over tasks rated
  by three or more labelers, P_e from the pooled label shares;
  each task's agreement uses its own rater count. Fleiss, J. L.
  (1971), <https://doi.org/10.1037/h0031619>.
- Randolph free-marginal multirater kappa — same observed
  agreement, P_e = 1/q with q the number of categories in the
  label set, κ_free = (P̄ − 1/q) / (1 − 1/q). Randolph, J. J.
  (2005), ERIC ED490661,
  <https://files.eric.ed.gov/fulltext/ED490661.pdf>.
- Conger's kappa — same observed agreement, P_e averaged over
  labeler pairs from each labeler's own category proportions,
  shown only for a fixed panel of three or more labelers on
  every included task. Conger, A. J. (1980),
  <https://doi.org/10.1037/0033-2909.88.2.322>.
- Light's kappa — Cohen's kappa computed for every labeler pair
  of a fixed panel of three or more labelers, then averaged,
  pair count shown. Light, R. J. (1971),
  <https://doi.org/10.1037/h0031643>.
- Krippendorff's alpha (nominal) — α = 1 − D_o/D_e over the
  coincidence matrix, handling missing ratings and more than two
  labelers. Krippendorff, K. (2011),
  <https://repository.upenn.edu/asc_papers/43>. Published worked
  example checked in the tests: α = 0.743 nominal
  (<https://www.statsmodels.org/dev/generated/statsmodels.stats.inter_rater.krippendorff_alpha.html>).
- Wilson score interval — the error-rate interval on the review
  sample page, at the confidence level the lead declares (90/95/99%,
  z = 1.644854 / 1.959964 / 2.575829 from the standard normal).
  Wilson, E. B. (1927), Journal of the American Statistical
  Association 22:209-212,
  <https://doi.org/10.1080/01621459.1927.10502953>. No
  finite-population correction is applied; the page says so, and a
  fully reviewed population is shown as an exact census rate.
- CSV task lists — no canonical schema exists, so column names and the
  delimiter are confirmed by you at import, never guessed
  (<https://labelstud.io/guide/export.html>, CSV section). Required
  cells are the id, the text or image, and the date when you name a
  date column; an existing label and its labeler are either both
  present or both empty. An empty required cell is an error with its
  line number, never filled with a program value.

Anything with no source — the label set, the overlap size, the quality
bar, the review sample size, seed, and confidence level, any pass/fail reading of kappa or alpha — is a choice the QA lead
makes in the program, by name. The program never invents it and never
hides behind a default.

Sources: the verified references are collected in
[sources.md](sources.md).
