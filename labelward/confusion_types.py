"""Row shapes for the confusion report."""

from typing import TypedDict


class ConfusionLabelRow(TypedDict):
    label: str
    support: int
    predicted: int
    true_positive: int
    false_positive: int
    false_negative: int
    precision: float | None
    recall: float | None
    f1: float | None
    f0_5: float | None
    f2: float | None
    jaccard: float | None
    fowlkes_mallows: float | None
    true_negative: int
    specificity: float | None
    negative_predictive_value: float | None
    youden_j: float | None
    markedness: float | None
    positive_likelihood_ratio: float | None
    negative_likelihood_ratio: float | None
    diagnostic_odds_ratio: float | None
    prevalence: float | None
    label_bias: float | None
    bias_minus_prevalence: float | None


class ConfusionLabelerRow(TypedDict):
    labeler_id: int
    labeler_name: str
    compared: int
    correct: int
    accuracy: float | None
    macro_f1: float | None
    macro_f1_labels: int
    median_f1: float | None
    median_f1_labels: int
    weighted_f1: float | None
    macro_f0_5: float | None
    macro_f0_5_labels: int
    macro_f2: float | None
    macro_f2_labels: int
    macro_jaccard: float | None
    macro_jaccard_labels: int
    macro_fowlkes_mallows: float | None
    macro_fowlkes_mallows_labels: int
    mcc: float | None
    macro_precision: float | None
    macro_precision_labels: int
    weighted_precision: float | None
    weighted_precision_labels: int
    weighted_specificity: float | None
    weighted_specificity_labels: int
    balanced_accuracy: float | None
    balanced_accuracy_labels: int
    g_mean: float | None
    g_mean_labels: int
    macro_specificity: float | None
    macro_specificity_labels: int
    macro_negative_predictive_value: float | None
    macro_negative_predictive_value_labels: int
    weighted_negative_predictive_value: float | None
    weighted_negative_predictive_value_labels: int
    macro_youden_j: float | None
    macro_youden_j_labels: int
    weighted_youden_j: float | None
    weighted_youden_j_labels: int
    macro_markedness: float | None
    macro_markedness_labels: int
    weighted_markedness: float | None
    weighted_markedness_labels: int
    macro_positive_likelihood_ratio: float | None
    macro_positive_likelihood_ratio_labels: int
    macro_negative_likelihood_ratio: float | None
    macro_negative_likelihood_ratio_labels: int
    macro_diagnostic_odds_ratio: float | None
    macro_diagnostic_odds_ratio_labels: int
    matrix: dict[str, dict[str, int]]
    per_label: list[ConfusionLabelRow]


class ConfusionReport(TypedDict):
    labels: list[str]
    labelers: list[ConfusionLabelerRow]
