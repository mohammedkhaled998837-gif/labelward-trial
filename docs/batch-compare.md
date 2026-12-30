# Batch compare, summary, tasks, confusion matrices

This page explains how two batches are compared side by side and how their confusion matrices are read.

**Batch compare.** The **Batch compare** page puts two batches'
quality side by side: you choose the left and right batch —
nothing is preselected and no winner is declared. Each side shows
tasks, agreed over compared double-labeled tasks with the
agreement percent, Cohen's kappa (Cohen 1960,
https://doi.org/10.1177/001316446002000104) for the single labeler
pair, Krippendorff's alpha, final tasks with the final share
(final over all tasks), tasks with no final,
adjudications with the adjudication share (adjudications over
all tasks), and open rework with the open rework share (open
rework over all tasks), with a difference column of right
minus left. Beside the pair count, each side and every CSV row
(`median_compare_compared_per_pair`) show the **median compared
tasks per labeler pair** in that batch: the middle per-pair
compared count, or the mean of the two middle counts for an
even pair count, each compared pair weighted equally, exact
Fraction (median definition: [docs/sources.md](sources.md)).
A pair that never compared is not invented as a zero, a batch
with no compared pair is undefined, never 0, a difference
against an undefined side is undefined too, and no typical
compared count is imposed. A zero denominator or no variation is **undefined**,
never 0, and a difference against an undefined side is undefined
too. The same batch on both sides is refused by name, and the CSV
download carries both sides and the difference. The **Printable
comparison** page puts the same comparison on one clean page with
no form or navigation, ready to print or save as PDF and sign by
hand; it reads the same report as the screen and CSV, so the paper
copy cannot disagree with either.

**Printable batch summary.** The batch's **Printable batch
summary** page puts the batch's identity (type, project, labels,
overlap chosen, archived state, instructions, quality bar,
delivery), progress (tasks, finals with their provenance, tasks
with no final and why, agreement and Krippendorff's alpha, open
rework), finals per label, and assignment counts per labeler on
one clean page with no editing controls or navigation, ready to
print or save as PDF and sign by hand. It reads the same batch
record and quality report as the batch screen, so the printed
copy cannot disagree with it; a share with nothing behind it is
**undefined**, never 0, no threshold is set by the program, and
the same summary downloads as one CSV (identity, summary, label
and labeler rows) with formula cells escaped. Beside the final
total the batch screen, the printable summary, and the summary
CSV (`median_finals_per_label`) show the **median finals per
label**: the middle per-label final count over every label in
the label set, or the mean of the two middle counts for an even
number of labels (median definition:
[docs/sources.md](sources.md)); a label with no finals
counts a real 0, with no labels it is undefined, never 0, and no
typical finals-per-label count is set. The batch's
**Tasks** page lists every task with its content, answers, final
label or box set, and provenance or why there is no final yet —
an excluded task named excluded with who and why — and the same
rows print on a clean **Printable tasks** sheet (signature lines,
no form; an archived batch named archived) and download as CSV
with formula cells escaped. Median answers per task beside the
task counts is the middle active-answer count over every listed
task (the mean of the two middle counts for an even task count),
after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location; withdrawn answers stay out, a task
with no active answer counts 0, no listed task leaves it
undefined, no typical answers-per-task is set, and
`median_answers_per_task` rides on every tasks CSV row.

**Confusion matrices.** The batch's **Confusion matrices** page puts
each labeler's current answers against the final label (rows final,
columns predicted), with precision, recall, and F1 per label:
precision is correct predictions of a label over everything predicted
as it, recall is correct predictions over everything whose final label
it is, and F1 is their harmonic mean 2PR/(P+R) (scikit-learn
f1_score, [docs/sources.md](sources.md)), computed in count form
2TP/(2TP+FP+FN); macro F1 beside each labeler is the mean of the
defined per-label F1 values, with the label count. Median F1
beside it is their middle value (the mean of the two middle
values for an even count; NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location, [docs/sources.md](sources.md)),
with the same label count. A one-sided label — never predicted
while finals carry it, or predicted while no final carries it —
scores F1 0.0000 and stays in both; precision or recall alone
with a zero denominator, and F1 only when the label was neither
predicted nor in any final, is shown as **undefined**, never 0,
and median F1 is undefined when no per-label F1 is defined.
Matthews correlation coefficient (MCC,
multiclass form, Gorodkin 2004; scikit-learn matthews_corrcoef,
[docs/sources.md](sources.md)) beside accuracy uses every cell of the matrix, so
never finding a rare label cannot hide behind accuracy; it is
**undefined**, never 0 or 1, when nothing is compared or a single
label appears on either side. Weighted F1 beside macro F1 weights
each label's F1 by its support (scikit-learn f1_score
average='weighted', [docs/sources.md](sources.md)), so the prevalence view sits
next to the equal-label view; a label with no support carries
weight 0, and it is **undefined**, never 0, when nothing is
compared. F0.5 and F2 per label beside F1 are the F-beta scores
at beta 0.5 and 2 (scikit-learn fbeta_score, [docs/sources.md](sources.md)),
count form (1+beta^2)TP/((1+beta^2)TP+FP+beta^2 FN): beta below
1 weights precision more, beta above 1 weights recall more, and
macro F0.5 and macro F2 are the means of the defined per-label
values with the label count; a one-sided label scores 0.0000 and
stays in the mean, and they are **undefined**, never 0, only
when the label was neither predicted nor in any final.
Balanced accuracy beside it is macro
recall over labels with support (scikit-learn
balanced_accuracy_score, [docs/sources.md](sources.md)), with the averaged label
count, so a majority label cannot hide never finding a rare one
behind plain accuracy; it is **undefined**, never 0, when no label
has support, and no pass/fail band is applied. G-mean beside
balanced accuracy is the geometric mean of per-label recall over
labels with support, the k-th root of the product of the k recalls
(Kubat & Matwin 1997, [docs/sources.md](sources.md)), with the label count; a
supported label never found gives a real 0, and it is
**undefined**, never 0, when no label has support. Jaccard per label
beside F1 is the plain overlap TP/(TP+FP+FN) between what the
labeler predicted as the label and what finally carries it
(scikit-learn jaccard_score, [docs/sources.md](sources.md)), and macro Jaccard
beside macro F1 is the mean of the defined per-label values with
the label count; a one-sided label scores 0.0000 and stays in the
mean, and Jaccard is **undefined**, never 0, only when the label
was neither predicted nor in any final. Fowlkes-Mallows per
label beside Jaccard is the geometric mean of precision and
recall, TP/sqrt((TP+FP)(TP+FN)) (Fowlkes & Mallows 1983;
scikit-learn fowlkes_mallows_score, [docs/sources.md](sources.md)), and macro
Fowlkes-Mallows beside macro Jaccard is the mean of the defined
per-label values with the label count; a one-sided label scores
0.0000 and stays in the mean, and Fowlkes-Mallows is
**undefined**, never 0, only when the label was neither
predicted nor in any final. Specificity per
label beside recall is TN/(TN+FP), true negatives over every
task whose final label is not that label (Altman & Bland, BMJ
1994, [doi:10.1136/bmj.308.6943.1552](https://doi.org/10.1136/bmj.308.6943.1552), [docs/sources.md](sources.md)), and macro
specificity beside balanced accuracy is the mean of the defined
per-label values with the label count; it is **undefined**,
never 0, when the label was neither predicted nor in any final
or has no final negatives. Weighted specificity beside macro
specificity weights each supported label's specificity by its
support, with the supported label count; a supported label with
undefined specificity makes it **undefined**, never a silent 0. Negative predictive value per
label beside specificity is TN/(TN+FN), true negatives over
every task not predicted as that label (Altman & Bland, BMJ
1994, [doi:10.1136/bmj.309.6947.102](https://doi.org/10.1136/bmj.309.6947.102), [docs/sources.md](sources.md)), and macro
negative predictive value beside macro specificity is the mean
of the defined per-label values with the label count; it is
**undefined**, never 0, when the label was neither predicted
nor in any final or nothing was predicted away from it. Weighted
negative predictive value beside macro weights each supported
label's value by its support, with the supported label count; a
supported label with undefined value makes it **undefined**,
never a silent 0.
Youden's J per label beside
specificity is recall + specificity - 1 (Youden 1950,
[doi:10.1002/1097-0142(1950)3:1<32::AID-CNCR2820030106>3.0.CO;2-3](https://doi.org/10.1002/1097-0142%281950%293%3A1%3C32%3A%3AAID-CNCR2820030106%3E3.0.CO%3B2-3),
[docs/sources.md](sources.md)), and macro Youden's J is the mean of the defined
per-label values with the label count; it is **undefined**, never
0, when recall or specificity is undefined. Weighted Youden's J
beside macro weights each supported label's value by its support,
with the supported label count; a supported label with undefined
value makes it **undefined**, never a silent 0.
Markedness per label beside Youden's J is precision + negative
predictive value - 1 (Powers 2011, Journal of Machine Learning
Technologies 2(1), 37-63, [docs/sources.md](sources.md)), the dual of
Youden's J, and macro markedness is the mean of the defined
per-label values with the label count; it is **undefined**,
never 0, when precision or negative predictive value is
undefined. Weighted markedness beside macro weights each
supported label's value by its support, with the supported
label count; a supported label with undefined value makes it
**undefined**, never a silent 0.
Macro precision beside balanced accuracy is the mean of the
defined per-label precision values (scikit-learn precision_score
average='macro', [docs/sources.md](sources.md)), with the label count; a label
never predicted is excluded, never scored 0, a label predicted
but never final scores a real 0 and stays in the mean, and it is
**undefined**, never 0, when no label was predicted.
Prevalence per label beside markedness is support/compared and
label bias per label is predicted/compared (Powers 2011,
Journal of Machine Learning Technologies 2(1), 37-63,
[docs/sources.md](sources.md)), with bias minus prevalence beside them:
positive when the labeler uses the label more often than
finals carry it, negative when less. A label in neither
marginal is a real 0; it is **undefined**, never 0, only when
nothing is compared. There is no macro value, since the shares
sum to 1.
Positive likelihood ratio per label beside Youden's J is
recall/(1-specificity) and negative likelihood ratio is
(1-recall)/specificity (Deeks & Altman, BMJ 2004,
[doi:10.1136/bmj.329.7458.168](https://doi.org/10.1136/bmj.329.7458.168), [docs/sources.md](sources.md)), and macro
values are the mean of the defined per-label values with the
label count; they are **undefined**, never an invented
infinity or 0, when recall or specificity is undefined or
the denominator is 0.
Diagnostic odds ratio per label beside the likelihood ratios is
(TP*TN)/(FP*FN), the ratio of the positive to the negative
likelihood ratio (Glas et al. 2003,
[doi:10.1016/S0895-4356(03)00177-X](https://doi.org/10.1016/S0895-4356(03)00177-X), [docs/sources.md](sources.md)), and macro
diagnostic odds ratio is the mean of the defined per-label
values with the label count; it is **undefined**, never an
invented infinity or continuity correction, when the label was
neither predicted nor in any final or FP or FN is 0.
Excluded and gold
tasks never enter, tasks with no final yet are not compared, and a
detection batch is refused by name because its finals are box sets,
not labels. The CSV carries one row per labeler and label with the
matrix counts, support, predicted, true/false positives and
negatives, precision, macro precision with its label count,
weighted precision with its supported label count,
weighted specificity with its supported label count,
recall, F1, macro F1 with its label count, median F1 with its
label count, weighted F1, F0.5, macro F0.5 with its label count,
F2, macro F2 with its label count, Jaccard, macro Jaccard with its
label count,
Fowlkes-Mallows, macro Fowlkes-Mallows with its label count, MCC,
balanced accuracy with its label count, G-mean with its label
count, true negatives,
specificity, macro specificity with its label count, negative
predictive value, macro negative predictive value with its
label count, weighted negative predictive value with its
supported label count, Youden's J, macro Youden's J with its label
count, weighted Youden's J with its supported label count,
markedness, macro markedness with its label count, weighted
markedness with its supported label count,
positive and negative likelihood ratios with their
macro values and label counts, diagnostic odds ratio, macro
diagnostic odds ratio with its label count, prevalence, label
bias, bias minus prevalence, and accuracy. A printable sheet of
the same matrices (signature lines, no form; an archived batch
prints named as archived) is linked from the page.

Sources: the verified references are collected in
[sources.md](sources.md).
