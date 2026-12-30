"""Per-labeler confusion matrix against final labels.

Rows are the final label, columns the labeler's current answer.
Precision is true positives over everything predicted as the label;
recall is true positives over everything whose final label it is.
F1 per label is the harmonic mean 2PR/(P+R) (scikit-learn f1_score,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html),
in count form 2TP/(2TP+FP+FN); a one-sided label scores F1 0.0 and
stays in the summaries. Macro F1 is the mean of the defined
per-label F1 values; median F1 is their middle value (the mean of
the two middle values for an even count; NIST/SEMATECH e-Handbook
1.3.5.1), with the label count beside both. Precision or recall
alone with a zero denominator is undefined (None), never 0; F1 is
undefined only when predicted and support are both 0.
Matthews correlation coefficient (MCC) per labeler is the
multiclass form (Gorodkin 2004; scikit-learn matthews_corrcoef,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.matthews_corrcoef.html):
(c*s - sum p_k t_k) / sqrt((s^2 - sum p_k^2)(s^2 - sum t_k^2)) with
s compared, c correct, p_k predicted counts, t_k final counts. It
uses every cell, so a labeler who never finds a rare label cannot
hide behind accuracy. Undefined (None) when nothing is compared or
the denominator is 0 (a single label on either side), never 0 or 1.
Weighted F1 per labeler weights each label's F1 by its support
(scikit-learn f1_score average='weighted',
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html):
sum(support_k * F1_k) / sum(support_k), beside macro F1 so the
prevalence and equal-label views sit together; no band is applied.
A label with no support has weight 0; undefined when nothing is
compared, never 0.
F0.5 and F2 per label are the F-beta scores at beta 0.5 and 2
(scikit-learn fbeta_score,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fbeta_score.html),
count form (1+beta^2)TP/((1+beta^2)TP+FP+beta^2 FN), beside F1:
beta below 1 weights precision more, beta above 1 weights recall
more, so both views sit next to the equal-weight F1 and neither
is preselected. Macro F0.5 and macro F2 are the means of the
defined per-label values, with the label count beside them. A
one-sided label scores 0.0 and stays in the mean; undefined
(None) only when the label was neither predicted nor in any
final, and macro undefined when no label is defined, never 0.
No pass/fail band is applied.
Jaccard index per label is the plain overlap TP/(TP+FP+FN)
between what the labeler predicted as the label and what finally
carries it (scikit-learn jaccard_score,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.jaccard_score.html),
beside F1, which double-counts true positives. Macro Jaccard is
the unweighted mean of the defined per-label values, with the
label count beside it. A one-sided label scores 0.0 and stays in
the mean; undefined (None) only when the label was neither
predicted nor in any final, and macro undefined when no label is
defined, never 0. No pass/fail band is applied.
Fowlkes-Mallows index per label is the geometric mean of
precision and recall, TP/sqrt((TP+FP)(TP+FN)) (Fowlkes & Mallows
1983; scikit-learn fowlkes_mallows_score,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fowlkes_mallows_score.html),
beside Jaccard: where Jaccard counts the plain overlap, this
weights a label found often but predicted loosely differently
from F1's harmonic mean. Macro Fowlkes-Mallows is the unweighted
mean of the defined per-label values, with the label count beside
it. A one-sided label scores 0.0 and stays in the mean; undefined
(None) only when the label was neither predicted nor in any
final, and macro undefined when no label is defined, never 0.
No pass/fail band is applied.
Specificity per label is TN/(TN+FP), true negatives over every
task whose final label is not that label (Altman & Bland, BMJ
1994, doi:10.1136/bmj.308.6943.1552), beside recall: recall asks
how much of the label was found, specificity how rarely other
finals were called this label. Macro specificity is the mean of
the defined per-label values, with the label count beside it.
Undefined (None) when the label was neither predicted nor in any
final (absence is not scored 1), or when it has no final
negatives (TN+FP=0); macro undefined when no label is defined,
never 0. Weighted specificity weights each supported label's specificity
by its support, beside macro with the supported label count; a
supported label with undefined specificity makes it undefined,
never a silent 0. No pass/fail band is applied.
Negative predictive value per label is TN/(TN+FN), true negatives
over every task not predicted as that label (Altman & Bland, BMJ
1994, doi:10.1136/bmj.309.6947.102), beside specificity:
precision is the positive predictive value, this its pair for
negative predictions. Macro NPV is the mean of the defined
per-label values, label count beside it. Weighted NPV weights
each supported label's value by its support, beside macro with
the supported label count; a supported label with undefined
value makes it undefined, never a silent 0. Undefined (None)
when the label was neither predicted nor in any final, or when
nothing was predicted away from it (TN+FN=0); macro undefined
when no label is defined, never 0.
Youden's J per label is recall + specificity - 1 (Youden 1950,
doi:10.1002/1097-0142(1950)3:1<32::AID-CNCR2820030106>3.0.CO;2-3),
beside specificity: one number for how much of the label was
found without calling other finals this label. Macro Youden's J
is the mean of the defined per-label values, with the label count
beside it. Weighted Youden's J weights each supported label's
value by its support, beside macro with the supported label
count; undefined supported value makes it undefined, never
a silent 0. Undefined (None) when recall or specificity is
undefined; macro undefined when no label is defined, never 0.
No pass/fail band is applied.
Markedness per label is precision + negative predictive value
- 1 (Powers 2011, "Evaluation: From Precision, Recall and
F-Measure to ROC, Informedness, Markedness & Correlation",
Journal of Machine Learning Technologies 2(1), 37-63), beside
Youden's J: Youden's J (informedness) combines recall and
specificity, markedness its dual combines precision and
negative predictive value, how strongly predicting this label,
or away from it, marks the final label. Macro markedness is
the mean of the defined per-label values, with the label count
beside it. Weighted markedness weights supported labels by
support beside macro; undefined supported value, undefined.
Undefined (None) when precision or negative
predictive value is undefined (the label never predicted, the
label absent, or nothing predicted away from it); macro
undefined when no label is defined, never 0. Perfect is a
real 1, all flipped a real -1. No pass/fail band is applied.
Positive likelihood ratio per label is recall/(1-specificity)
and negative likelihood ratio is (1-recall)/specificity
(Deeks & Altman, BMJ 2004, doi:10.1136/bmj.329.7458.168),
beside Youden's J: how much a prediction as this label, or
away from it, shifts the odds. Macro values are means of the
defined per-label values, with label counts beside them.
Undefined (None) when recall or specificity is undefined, or
the denominator is 0 (specificity 1 for the positive ratio,
0 for the negative), never an invented infinity or 0; macro
undefined when no label is defined. No band is applied.
Diagnostic odds ratio per label is (TP*TN)/(FP*FN), the ratio
of the positive to the negative likelihood ratio (Glas et al.
2003, doi:10.1016/S0895-4356(03)00177-X), beside the likelihood
ratios: one number for how strongly predicting this label, over
predicting away from it, separates its finals from the rest.
Macro diagnostic odds ratio is the mean of the defined per-label
values, with the label count beside it. Undefined (None) when
the label was neither predicted nor in any final, or FP or FN
is 0 (never an invented infinity or continuity correction);
macro undefined when no label is defined. No band is applied.
Prevalence per label is support/compared, the share of finals
carrying the label, and label bias per label is
predicted/compared, the share of the labeler's answers carrying
it (Powers 2011, "Evaluation: From Precision, Recall and
F-Measure to ROC, Informedness, Markedness & Correlation",
Journal of Machine Learning Technologies 2(1), 37-63, RP/N and
PP/N), beside markedness, with bias minus prevalence beside
them: positive when the labeler uses the label more often than
finals carry it, negative when less. A label neither predicted
nor in any final is a real 0 in both shares, a measured absence;
undefined (None) only when nothing is compared, never an
invented 0. There is no macro value: the shares sum to 1, so a
mean over labels would always be 1 over the label count. No
pass/fail band is applied.
Macro precision per labeler is the mean of the defined per-label
precision values (scikit-learn precision_score average='macro',
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html),
with the averaged label count beside it, beside balanced accuracy:
balanced accuracy averages recall over labels with support, macro
precision averages precision over labels the labeler predicted at
all. A label never predicted has undefined precision and is
excluded, never scored 0; a label predicted but never final scores
a real 0 and stays in the mean. Undefined (None) when no label was
predicted, never 0. No pass/fail band is applied.
Balanced accuracy per labeler is macro recall: the mean of per-label
recall over labels with support (scikit-learn balanced_accuracy_score,
https://scikit-learn.org/stable/modules/generated/sklearn.metrics.balanced_accuracy_score.html),
with the averaged label count beside it, so a majority label cannot
hide never finding a rare one behind plain accuracy. Undefined
(None) when no label has support, never 0. No pass/fail band is
applied.
G-mean per labeler is the geometric mean of per-label recall over
labels with support: the k-th root of the product of the k recalls
(Kubat & Matwin 1997, "Addressing the curse of imbalanced training
sets: one-sided selection", ICML 1997), beside balanced accuracy:
where balanced accuracy averages recall, G-mean falls to a real 0
when a supported label is never found. A label with no support is
excluded and the label count shown beside it. Undefined (None)
when no label has support, never 0. No pass/fail band is applied.
Excluded tasks and gold tasks never enter; the caller passes real,
non-excluded tasks with a final label only.
"""

import math
from collections.abc import Iterable, Sequence

from .confusion_csv import confusion_csv
from .confusion_types import (
    ConfusionLabelerRow,
    ConfusionLabelRow,
    ConfusionReport,
)
from .confusion_weighted import mean_or_none, median_or_none, weighted_label_values

__all__ = [
    "ConfusionLabelRow",
    "ConfusionLabelerRow",
    "ConfusionReport",
    "confusion_csv",
    "confusion_report",
]


def confusion_report(
    labels: Sequence[str],
    roster: Iterable[tuple[int, str]],
    answers: Iterable[tuple[int, str, str, str]],
) -> ConfusionReport:
    """answers: (labeler_id, labeler_name, predicted, final)."""
    names: dict[int, str] = dict(roster)
    matrices: dict[int, dict[str, dict[str, int]]] = {}
    compared: dict[int, int] = {}
    correct: dict[int, int] = {}

    def matrix_for(labeler_id: int) -> dict[str, dict[str, int]]:
        if labeler_id not in matrices:
            matrices[labeler_id] = {
                final: {predicted: 0 for predicted in labels} for final in labels
            }
            compared[labeler_id] = 0
            correct[labeler_id] = 0
        return matrices[labeler_id]

    for labeler_id in names:
        matrix_for(labeler_id)
    for labeler_id, name, predicted, final in answers:
        names.setdefault(labeler_id, name)
        matrix = matrix_for(labeler_id)
        if final not in matrix or predicted not in matrix[final]:
            continue
        matrix[final][predicted] += 1
        compared[labeler_id] += 1
        if predicted == final:
            correct[labeler_id] += 1
    labelers: list[ConfusionLabelerRow] = []
    for labeler_id in sorted(names, key=lambda i: names[i].casefold()):
        matrix = matrices[labeler_id]
        per_label: list[ConfusionLabelRow] = []
        for label in labels:
            support = sum(matrix[label].values())
            predicted_count = sum(matrix[final][label] for final in labels)
            tp = matrix[label][label]
            precision = tp / predicted_count if predicted_count else None
            recall = tp / support if support else None
            false_positive = predicted_count - tp
            false_negative = support - tp
            true_negative = compared[labeler_id] - tp - false_positive - false_negative
            if not (predicted_count or support):
                specificity = None
            elif true_negative + false_positive:
                specificity = true_negative / (true_negative + false_positive)
            else:
                specificity = None
            if not (predicted_count or support):
                negative_predictive_value = None
            elif true_negative + false_negative:
                negative_predictive_value = true_negative / (
                    true_negative + false_negative
                )
            else:
                negative_predictive_value = None
            youden_j = (
                recall + specificity - 1
                if recall is not None and specificity is not None
                else None
            )
            markedness = (
                precision + negative_predictive_value - 1
                if precision is not None and negative_predictive_value is not None
                else None
            )
            positive_likelihood_ratio = (
                recall / (1 - specificity)
                if recall is not None and specificity is not None and specificity != 1
                else None
            )
            negative_likelihood_ratio = (
                (1 - recall) / specificity
                if recall is not None and specificity
                else None
            )
            diagnostic_odds_ratio = (
                (tp * true_negative) / (false_positive * false_negative)
                if (predicted_count or support) and false_positive and false_negative
                else None
            )
            compared_total = compared[labeler_id]
            prevalence = support / compared_total if compared_total else None
            label_bias = predicted_count / compared_total if compared_total else None
            bias_minus_prevalence = (
                label_bias - prevalence
                if label_bias is not None and prevalence is not None
                else None
            )
            f1_denominator = 2 * tp + false_positive + false_negative
            f1 = 2 * tp / f1_denominator if f1_denominator else None
            f0_5_denominator = 1.25 * tp + false_positive + 0.25 * false_negative
            f0_5 = 1.25 * tp / f0_5_denominator if f0_5_denominator else None
            f2_denominator = 5 * tp + false_positive + 4 * false_negative
            f2 = 5 * tp / f2_denominator if f2_denominator else None
            jaccard_denominator = tp + false_positive + false_negative
            jaccard = tp / jaccard_denominator if jaccard_denominator else None
            if not jaccard_denominator:
                fowlkes_mallows = None
            elif not tp:
                fowlkes_mallows = 0.0
            else:
                fowlkes_mallows = tp / math.sqrt(
                    (tp + false_positive) * (tp + false_negative)
                )
            per_label.append(
                {
                    "label": label,
                    "support": support,
                    "predicted": predicted_count,
                    "true_positive": tp,
                    "false_positive": false_positive,
                    "false_negative": false_negative,
                    "precision": precision,
                    "recall": recall,
                    "f1": f1,
                    "f0_5": f0_5,
                    "f2": f2,
                    "jaccard": jaccard,
                    "fowlkes_mallows": fowlkes_mallows,
                    "true_negative": true_negative,
                    "specificity": specificity,
                    "negative_predictive_value": negative_predictive_value,
                    "youden_j": youden_j,
                    "markedness": markedness,
                    "positive_likelihood_ratio": positive_likelihood_ratio,
                    "negative_likelihood_ratio": negative_likelihood_ratio,
                    "diagnostic_odds_ratio": diagnostic_odds_ratio,
                    "prevalence": prevalence,
                    "label_bias": label_bias,
                    "bias_minus_prevalence": bias_minus_prevalence,
                }
            )
        total = compared[labeler_id]
        mcc = None
        if total:
            predicted_sq = sum(per["predicted"] ** 2 for per in per_label)
            support_sq = sum(per["support"] ** 2 for per in per_label)
            denominator_sq = (total**2 - predicted_sq) * (total**2 - support_sq)
            if denominator_sq > 0:
                numerator = correct[labeler_id] * total - sum(
                    per["predicted"] * per["support"] for per in per_label
                )
                mcc = numerator / math.sqrt(denominator_sq)
        defined_f1 = [per["f1"] for per in per_label if per["f1"] is not None]
        weighted_f1 = (
            sum(
                per["support"] * per["f1"] for per in per_label if per["f1"] is not None
            )
            / total
            if total
            else None
        )
        defined_f0_5 = [per["f0_5"] for per in per_label if per["f0_5"] is not None]
        defined_f2 = [per["f2"] for per in per_label if per["f2"] is not None]
        defined_jaccard = [
            per["jaccard"] for per in per_label if per["jaccard"] is not None
        ]
        defined_fowlkes = [
            per["fowlkes_mallows"]
            for per in per_label
            if per["fowlkes_mallows"] is not None
        ]
        defined_precision = [
            per["precision"] for per in per_label if per["precision"] is not None
        ]
        supported = [per for per in per_label if per["support"]]
        (
            weighted_precision,
            weighted_specificity,
            weighted_npv,
            weighted_youden,
            weighted_markedness,
        ) = weighted_label_values(supported, total)
        defined_recall = [
            per["recall"] for per in per_label if per["recall"] is not None
        ]
        defined_specificity = [
            per["specificity"] for per in per_label if per["specificity"] is not None
        ]
        defined_npv = [
            per["negative_predictive_value"]
            for per in per_label
            if per["negative_predictive_value"] is not None
        ]
        defined_youden = [
            per["youden_j"] for per in per_label if per["youden_j"] is not None
        ]
        defined_markedness = [
            per["markedness"] for per in per_label if per["markedness"] is not None
        ]
        defined_positive_lr = [
            per["positive_likelihood_ratio"]
            for per in per_label
            if per["positive_likelihood_ratio"] is not None
        ]
        defined_negative_lr = [
            per["negative_likelihood_ratio"]
            for per in per_label
            if per["negative_likelihood_ratio"] is not None
        ]
        defined_dor = [
            per["diagnostic_odds_ratio"]
            for per in per_label
            if per["diagnostic_odds_ratio"] is not None
        ]
        labelers.append(
            {
                "labeler_id": labeler_id,
                "labeler_name": names[labeler_id],
                "compared": total,
                "correct": correct[labeler_id],
                "accuracy": correct[labeler_id] / total if total else None,
                "macro_f1": (sum(defined_f1) / len(defined_f1) if defined_f1 else None),
                "macro_f1_labels": len(defined_f1),
                "median_f1": median_or_none(defined_f1),
                "median_f1_labels": len(defined_f1),
                "weighted_f1": weighted_f1,
                "macro_f0_5": (
                    sum(defined_f0_5) / len(defined_f0_5) if defined_f0_5 else None
                ),
                "macro_f0_5_labels": len(defined_f0_5),
                "macro_f2": (sum(defined_f2) / len(defined_f2) if defined_f2 else None),
                "macro_f2_labels": len(defined_f2),
                "macro_jaccard": (
                    sum(defined_jaccard) / len(defined_jaccard)
                    if defined_jaccard
                    else None
                ),
                "macro_jaccard_labels": len(defined_jaccard),
                "macro_fowlkes_mallows": (
                    sum(defined_fowlkes) / len(defined_fowlkes)
                    if defined_fowlkes
                    else None
                ),
                "macro_fowlkes_mallows_labels": len(defined_fowlkes),
                "mcc": mcc,
                "macro_precision": (
                    sum(defined_precision) / len(defined_precision)
                    if defined_precision
                    else None
                ),
                "macro_precision_labels": len(defined_precision),
                "weighted_precision": weighted_precision,
                "weighted_precision_labels": len(supported),
                "weighted_specificity": weighted_specificity,
                "weighted_specificity_labels": len(supported),
                "balanced_accuracy": (
                    sum(defined_recall) / len(defined_recall)
                    if defined_recall
                    else None
                ),
                "balanced_accuracy_labels": len(defined_recall),
                "g_mean": (
                    0.0
                    if 0.0 in defined_recall
                    else math.exp(
                        sum(math.log(recall) for recall in defined_recall)
                        / len(defined_recall)
                    )
                    if defined_recall
                    else None
                ),
                "g_mean_labels": len(defined_recall),
                "macro_specificity": (
                    sum(defined_specificity) / len(defined_specificity)
                    if defined_specificity
                    else None
                ),
                "macro_specificity_labels": len(defined_specificity),
                "macro_negative_predictive_value": (
                    sum(defined_npv) / len(defined_npv) if defined_npv else None
                ),
                "macro_negative_predictive_value_labels": len(defined_npv),
                "weighted_negative_predictive_value": weighted_npv,
                "weighted_negative_predictive_value_labels": len(supported),
                "macro_youden_j": mean_or_none(defined_youden),
                "macro_youden_j_labels": len(defined_youden),
                "weighted_youden_j": weighted_youden,
                "weighted_youden_j_labels": len(supported),
                "macro_markedness": mean_or_none(defined_markedness),
                "macro_markedness_labels": len(defined_markedness),
                "weighted_markedness": weighted_markedness,
                "weighted_markedness_labels": len(supported),
                "macro_positive_likelihood_ratio": (
                    sum(defined_positive_lr) / len(defined_positive_lr)
                    if defined_positive_lr
                    else None
                ),
                "macro_positive_likelihood_ratio_labels": len(defined_positive_lr),
                "macro_negative_likelihood_ratio": (
                    sum(defined_negative_lr) / len(defined_negative_lr)
                    if defined_negative_lr
                    else None
                ),
                "macro_negative_likelihood_ratio_labels": len(defined_negative_lr),
                "macro_diagnostic_odds_ratio": (
                    sum(defined_dor) / len(defined_dor) if defined_dor else None
                ),
                "macro_diagnostic_odds_ratio_labels": len(defined_dor),
                "matrix": matrix,
                "per_label": per_label,
            }
        )
    return {"labels": list(labels), "labelers": labelers}
