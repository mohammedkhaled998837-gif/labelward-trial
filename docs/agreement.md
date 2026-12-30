### 3. See who disagrees with whom

This page explains how to see where labelers agree and disagree in a batch, before and after rework.

The batch's **Agreement & disagreements** page shows, for the original
answers and separately for the current answers after any rework:

- **Raw agreement** as count and rate together (e.g. `6/10 = 0.6000`),
  never the rate alone.
- **Pairwise Cohen's kappa** for each pair of labelers, with the
  disagreement pairs. Source: Cohen (1960),
  <https://doi.org/10.1177/001316446002000104>
- **Krippendorff's alpha (nominal)** over all labelers. Source:
  Krippendorff (2011), <https://repository.upenn.edu/asc_papers/43>
- The **disagreement list**: each task, each labeler's answer, and its
  adjudication state. A printable agreement sheet beside it carries
  the same original and current agreement and the same list on one
  clean sheet for paper or PDF, with signature lines. The same page
  downloads as CSV, one row per original disagreement with the
  summary on every row.
- **Text span agreement**, when answers carry spans (Label Studio
  `labels` results with start/end offsets): per labeler pair and per
  labeler, the span counts, exact matches, partial matches with
  credit, and unmatched spans on each side, for the original and the
  current answers, on this page and in the quality report (Markdown
  and JSON). The matching rule is fixed and stated here so no number
  hides a choice: an exact match is the same label at the same start
  and end, matched one-to-one (duplicates need duplicates); a partial
  match pairs remaining same-label spans whose ranges overlap,
  one-to-one by largest overlap, and earns credit overlap/union of
  the two ranges. There is no threshold for you to set and none is
  applied for you: an overlapping same-label pair earns credit
  between 0 and 1, a different-label span never matches even at
  identical offsets, and a zero-length span matches only exactly.
  The pair exact Jaccard is exact/(spans A + spans B - exact), the
  plain overlap of the two exact-span sets (Jaccard index, as in
  scikit-learn's jaccard_score, [docs/sources.md](sources.md)), beside the exact
  rate, which double-counts exact matches. The pair credited rate is
  2*(exact + partial credit)/(spans A + spans B) and each labeler's
  credited share is (exact + partial
  credit)/their spans, always with the counts beside the rate and no
  pass/fail band. The median credited rate beside the pair rates is
  the middle pair credited rate (the mean of the two middle rates
  for an even pair count; NIST/SEMATECH e-Handbook 1.3.5.1,
  [docs/sources.md](sources.md)), each pair weighted equally,
  undefined when no pair was compared and never zero. Annotations without offsets are not spans and
  never enter these counts. A labeler's spans on one task import as
  one answer with several spans, same label at different offsets
  included; only an exact duplicate span is kept once, with a
  warning, and plain conflicting labels still reject the record.

If no double-labeled task is finished by both labelers, the page says
"no agreement measurable yet" with the counts — no 0%, no 100%, no
blank that looks like a number. When kappa or alpha is undefined (no
variation), it says so with the counts instead of printing 1.0 or 0.0.
No pass/fail band is applied to either measure; that judgment is
yours, with the counts in front of you.

For box (detection) batches, raw agreement, kappa and alpha are
nominal-label measures and are not computed, and no box-match rule is
claimed. The page and the quality report say so, show the true count
of double-labeled tasks finished by both, and give the exact box-set
match count (identical box sets only), labelled as exact match rather
than agreement. Tasks whose box sets differ are listed for
adjudication. A detection final is a box set and is named as one
wherever it appears — disagreement list, task page, and quality
report (Markdown and JSON) — never as a label. Per-labeler match
against the final and per-label final counts are likewise not
computed for boxes; the report instead gives the true number of
final box sets decided and the final boxes counted by category, and
no quality bar applies to a box batch.

**Box agreement (IoU).** From the agreement page, **Box
agreement (IoU)** compares the two labelers' boxes on every
double-labeled task: IoU (intersection area over union area) for
each candidate pair, one-to-one matching within the same label,
and the matched, missing (first labeler only), and extra (second
labeler only) boxes with the mean IoU of the matched pairs.
Beside the mean, the median IoU is the
middle matched-pair IoU (the mean of the two middle values for an
even pair count; NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location) on the screen, the printable page, and
in every CSV row as `median_iou`; with no matched pair it is
undefined, never 0. Beside IoU, each matched pair shows
its Dice coefficient (Dice 1945, Ecology 26(3), 297-302): twice the
intersection area over the sum of the two box areas, with the mean
Dice over matched pairs on the screen, the printable page, and a
`dice` column in the CSV; no good/bad band is invented for either
value, and with no matched boxes the mean Dice is not measurable,
never 0. Two boxes count as the same box only at
an IoU threshold **you** type in — there is no default and no sourced
value ([docs/sources.md](sources.md), COCO notes), so the screen asks first and the
CSV export refuses without one. Matching is optimal (it maximizes
total IoU) up to 12 boxes a side and greedy by descending IoU above
that; the result names the method. A degenerate box (width or height
not above 0) and percent-vs-pixel coordinate mixes are named as
problems and never matched. The CSV download carries one row per
matched, missing, or extra box with the threshold and method.
**Printable box agreement** shows every comparison as a clean page
for paper or PDF, with the same counts and rows and no form; it
refuses without a threshold, like the CSV.

**IoU disagreement review.** From the agreement page or the box
agreement page, **IoU disagreement review** lists only the
comparisons whose box sets disagree at the threshold you type
in (missing or extra boxes, or a named problem), worst first
by disagreement share — (missing + extra) / (matched + missing +
extra) — with the clean comparisons counted beside the queue and
the review share shown with its denominator. A comparison with
only problems has an undefined share, and the batch review share
is undefined when nothing was compared, never 0. The median
disagreement share of the listed rows (middle share, or mean of
the two middle shares; NIST/SEMATECH e-Handbook 1.3.5.1) sits
beside the review share on the screen, the printable sheet, and
CSV (`median_share_percent`); problem-only rows stay out of the
median, and with no listed share it is undefined, never 0. The threshold has
no default and no sourced value ([docs/sources.md](sources.md), COCO notes), so
the screen asks first and the CSV export refuses without one; the
CSV carries one row per comparison needing review, worst first,
with the threshold named. **Printable review** shows the same queue
as a clean page for paper or PDF, with the same counts and order
and no form; it refuses without a threshold, like the CSV.

Sources: the verified references are collected in
[sources.md](sources.md).
