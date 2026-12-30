"""Per-label agreement: which label drives disagreement.

Over tasks with two or more current answers, every unordered pair
of answers from distinct labelers is counted once. For each label
the pairs split into both-this-label and mixed (one answer this
label, the other a different label); the label's rate is
both / (both + mixed) — when a pair touches the label, how often
the other answer agrees with it. A label no pair touches (unused,
or only on single-answer tasks) has rate undefined, never 0; a
label touched only by mixed pairs has a real rate of 0. Overall
rate is same-label pairs over all pairs, undefined with no pairs.
Beside it stands the median label rate: the middle defined
per-label rate (mean of the two middle rates for an even count,
exact fractions of both over both plus mixed), each defined
label weighing equally however many pairs touch it, after
NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1
Measures of Location. Undefined labels stay out, and with no
defined rate the median is undefined, never 0. Beside it stands
the median assignments per label: the middle assignment count
over every label in the label set (mean of the two middle
counts for an even count, exact fractions), each label weighing
equally including a real zero for an unused label, after the
same NIST/SEMATECH e-Handbook 1.3.5.1. With no labels it is
undefined, never 0, and no typical assignments-per-label count
is invented. No pass/fail band is applied; that judgment is
the lead's.
"""

import io
from collections import Counter
from collections.abc import Iterable, Sequence
from fractions import Fraction
from itertools import combinations
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class LabelAgreementRow(TypedDict):
    """One label's assignments and pair counts."""

    label: str
    assignments: int
    tasks_touched: int
    both_pairs: int
    mixed_pairs: int
    rate: float | None


class LabelAgreementReport(TypedDict):
    """Per-label breakdown with the counts it rests on."""

    included_tasks: int
    fewer_than_two: int
    excluded_tasks: int
    pairs: int
    same_pairs: int
    overall_rate: float | None
    median_label_rate: float | None
    median_label_assignments: float | None
    per_label: list[LabelAgreementRow]


def label_agreement_report(
    label_set: Sequence[str],
    task_answers: Iterable[Sequence[str]],
    fewer_than_two: int,
    excluded_tasks: int,
) -> LabelAgreementReport:
    """Breakdown over tasks carrying two or more current answers.

    The caller passes included tasks only (two or more distinct
    labelers, current answers, excluded and gold already out) and
    the counts of what stayed out, so nothing is silently dropped.
    """
    assignments: Counter[str] = Counter()
    touched: Counter[str] = Counter()
    both: Counter[str] = Counter()
    mixed: Counter[str] = Counter()
    included = 0
    pairs = 0
    same_pairs = 0
    for answers in task_answers:
        included += 1
        assignments.update(answers)
        touched.update(set(answers))
        for first, second in combinations(answers, 2):
            pairs += 1
            if first == second:
                same_pairs += 1
                both[first] += 1
            else:
                mixed[first] += 1
                mixed[second] += 1
    labels = list(label_set) + sorted(set(assignments) - set(label_set))
    per_label: list[LabelAgreementRow] = []
    for label in labels:
        denominator = both[label] + mixed[label]
        per_label.append(
            {
                "label": label,
                "assignments": assignments[label],
                "tasks_touched": touched[label],
                "both_pairs": both[label],
                "mixed_pairs": mixed[label],
                "rate": both[label] / denominator if denominator else None,
            }
        )
    defined = sorted(
        Fraction(both[label], both[label] + mixed[label])
        for label in labels
        if both[label] + mixed[label]
    )
    median: Fraction | None = None
    if defined:
        middle = len(defined) // 2
        if len(defined) % 2:
            median = defined[middle]
        else:
            median = (defined[middle - 1] + defined[middle]) / 2
    counts = sorted(Fraction(row["assignments"]) for row in per_label)
    median_assignments: Fraction | None = None
    if counts:
        middle = len(counts) // 2
        if len(counts) % 2:
            median_assignments = counts[middle]
        else:
            median_assignments = (counts[middle - 1] + counts[middle]) / 2
    return {
        "included_tasks": included,
        "fewer_than_two": fewer_than_two,
        "excluded_tasks": excluded_tasks,
        "pairs": pairs,
        "same_pairs": same_pairs,
        "overall_rate": same_pairs / pairs if pairs else None,
        "median_label_rate": float(median) if median is not None else None,
        "median_label_assignments": (
            float(median_assignments) if median_assignments is not None else None
        ),
        "per_label": per_label,
    }


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _fmt_count(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.2f}"


def label_agreement_csv(report: LabelAgreementReport) -> str:
    """One row per label, undefined named, counts beside the rate."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "label",
            "assignments",
            "tasks_touched",
            "both_pairs",
            "mixed_pairs",
            "rate",
            "included_tasks",
            "fewer_than_two",
            "excluded_tasks",
            "pairs",
            "same_pairs",
            "overall_rate",
            "median_label_rate",
            "median_label_assignments",
        ]
    )
    for row in report["per_label"]:
        writer.writerow(
            [
                _csv_cell(row["label"]),
                row["assignments"],
                row["tasks_touched"],
                row["both_pairs"],
                row["mixed_pairs"],
                _fmt(row["rate"]),
                report["included_tasks"],
                report["fewer_than_two"],
                report["excluded_tasks"],
                report["pairs"],
                report["same_pairs"],
                _fmt(report["overall_rate"]),
                _fmt(report["median_label_rate"]),
                _fmt_count(report["median_label_assignments"]),
            ]
        )
    return out.getvalue()
