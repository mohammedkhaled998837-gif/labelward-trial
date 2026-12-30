"""Fleiss' kappa: chance-corrected agreement among many raters.

Fleiss, J. L. (1971), "Measuring nominal scale agreement among
many raters", Psychological Bulletin 76(5), 378-382,
https://doi.org/10.1037/h0031619. Fleiss fixed the number of
raters per task; a real batch varies, so each task's agreement
P_i uses that task's own rater count n_i:

    P_i = sum_j n_ij (n_ij - 1) / (n_i (n_i - 1))

Observed agreement is the mean of P_i over included tasks.
Beside it, the median task agreement is the middle P_i of the
included tasks (the mean of the two middle values for an even
count), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location; undefined when no task
qualifies, never 0.
Expected agreement is sum_j p_j^2, where p_j is label j's share
of all assignments on included tasks. Kappa is
(observed - expected) / (1 - expected).

Only tasks with three or more current label answers enter;
tasks with fewer are counted beside, never silently dropped.
Kappa is undefined (None, shown as "undefined") when no task
qualifies or when expected agreement is 1 — every included
answer the same label leaves no variation to correct for.
Beside it, Randolph's free-marginal multirater kappa
(Randolph 2005, ERIC ED490661,
https://files.eric.ed.gov/fulltext/ED490661.pdf) keeps the same
observed agreement and sets expected agreement to 1/q, where q is
the number of categories in the batch label set, including a
category nobody used (shown per label with 0 assignments):
kappa-free = (observed - 1/q) / (1 - 1/q). It is undefined when
no task qualifies or q < 2. Conger's kappa (Conger 1980,
https://doi.org/10.1037/0033-2909.88.2.322) keeps the same
observed agreement but does not pool marginals: chance agreement
is averaged over labeler pairs from each labeler's own category
proportions. That needs a fixed panel, so it is shown only when
the same set of three or more labelers rated every included task;
a varying panel, no included task, or chance agreement 1 is
undefined. Light's kappa (Light 1971,
https://doi.org/10.1037/h0031643) averages Cohen's kappa over
the labeler pairs of the same fixed panel, pair count shown;
it is undefined when the panel varies or any pair's chance
agreement is 1, never a mean over the remaining pairs. Beside the kappas, the
unanimous-task count and share say on how many included tasks
every answer carried the same label (that task's P_i is 1);
the share is undefined when no task qualifies, and a real 0
when no included task is unanimous. No pass/fail band is
applied; that judgment is the lead's.
"""

import io
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from itertools import combinations
from typing import Any, TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class FleissLabelRow(TypedDict):
    """One label's assignments and share on included tasks."""

    label: str
    assignments: int
    share: float | None


class FleissReport(TypedDict):
    """Fleiss' kappa with the counts it rests on."""

    included_tasks: int
    fewer_than_three: int
    excluded_tasks: int
    assignments: int
    observed: float | None
    median_task_agreement: float | None
    expected: float | None
    kappa: float | None
    categories: int
    randolph_kappa: float | None
    conger_panel_labelers: int | None
    conger_expected: float | None
    conger_kappa: float | None
    light_pairs: int | None
    light_kappa: float | None
    unanimous_tasks: int
    unanimous_share: float | None
    per_label: list[FleissLabelRow]


def fleiss_report(
    label_set: Sequence[str],
    task_answers: Iterable[Sequence[str] | Mapping[Any, str]],
    fewer_than_three: int,
    excluded_tasks: int,
) -> FleissReport:
    """Kappa over tasks carrying three or more current answers.

    The caller passes included tasks only (three or more distinct
    labelers, current answers, excluded and gold already out) and
    the counts of what stayed out, so nothing is silently dropped.
    """
    totals: Counter[str] = Counter()
    observed_sum = 0.0
    task_agreements: list[Fraction] = []
    included = 0
    assignments = 0
    panel: frozenset[Any] | None = None
    panel_fixed = True
    by_labeler: dict[Any, Counter[str]] = {}
    pair_agree: Counter[tuple[Any, Any]] = Counter()
    unanimous = 0
    for task in task_answers:
        if isinstance(task, Mapping):
            keys = frozenset(task)
            if panel is None:
                panel = keys
            elif keys != panel:
                panel_fixed = False
            for labeler, label in task.items():
                by_labeler.setdefault(labeler, Counter())[label] += 1
            for first, second in combinations(sorted(task, key=repr), 2):
                if task[first] == task[second]:
                    pair_agree[(first, second)] += 1
            answers: Sequence[str] = list(task.values())
        else:
            panel_fixed = False
            answers = task
        counts = Counter(answers)
        if len(counts) == 1:
            unanimous += 1
        n = len(answers)
        task_agreement = Fraction(
            sum(count * (count - 1) for count in counts.values()), n * (n - 1)
        )
        task_agreements.append(task_agreement)
        observed_sum += float(task_agreement)
        totals.update(counts)
        included += 1
        assignments += n
    labels = list(label_set) + sorted(set(totals) - set(label_set))
    per_label: list[FleissLabelRow] = [
        {
            "label": label,
            "assignments": totals.get(label, 0),
            "share": (totals.get(label, 0) / assignments if assignments else None),
        }
        for label in labels
    ]
    if not included:
        return {
            "included_tasks": 0,
            "fewer_than_three": fewer_than_three,
            "excluded_tasks": excluded_tasks,
            "assignments": 0,
            "observed": None,
            "median_task_agreement": None,
            "expected": None,
            "kappa": None,
            "categories": len(labels),
            "randolph_kappa": None,
            "conger_panel_labelers": None,
            "conger_expected": None,
            "conger_kappa": None,
            "light_pairs": None,
            "light_kappa": None,
            "unanimous_tasks": 0,
            "unanimous_share": None,
            "per_label": per_label,
        }
    ordered = sorted(task_agreements)
    middle = len(ordered) // 2
    median_task = (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )
    observed = observed_sum / included
    expected = sum((totals.get(label, 0) / assignments) ** 2 for label in labels)
    kappa = None if expected >= 1.0 else (observed - expected) / (1.0 - expected)
    categories = len(labels)
    randolph = (
        None
        if categories < 2
        else (observed - 1.0 / categories) / (1.0 - 1.0 / categories)
    )
    conger_panel: int | None = None
    conger_expected: float | None = None
    conger_kappa: float | None = None
    light_pairs: int | None = None
    light_kappa: float | None = None
    if panel_fixed and panel is not None and len(panel) >= 3:
        conger_panel = len(panel)
        pair_expected = [
            sum(
                (by_labeler[first].get(label, 0) / included)
                * (by_labeler[second].get(label, 0) / included)
                for label in labels
            )
            for first, second in combinations(sorted(panel, key=repr), 2)
        ]
        conger_expected = sum(pair_expected) / len(pair_expected)
        conger_kappa = (
            None
            if conger_expected >= 1.0
            else (observed - conger_expected) / (1.0 - conger_expected)
        )
        light_pairs = len(pair_expected)
        pair_kappas: list[float] = []
        for (first, second), chance in zip(
            combinations(sorted(panel, key=repr), 2),
            pair_expected,
            strict=True,
        ):
            if chance >= 1.0:
                pair_kappas = []
                break
            pair_observed = pair_agree[(first, second)] / included
            pair_kappas.append((pair_observed - chance) / (1.0 - chance))
        if pair_kappas:
            light_kappa = sum(pair_kappas) / len(pair_kappas)
    return {
        "included_tasks": included,
        "fewer_than_three": fewer_than_three,
        "excluded_tasks": excluded_tasks,
        "assignments": assignments,
        "observed": observed,
        "median_task_agreement": float(median_task),
        "expected": expected,
        "kappa": kappa,
        "categories": categories,
        "randolph_kappa": randolph,
        "conger_panel_labelers": conger_panel,
        "conger_expected": conger_expected,
        "conger_kappa": conger_kappa,
        "light_pairs": light_pairs,
        "light_kappa": light_kappa,
        "unanimous_tasks": unanimous,
        "unanimous_share": unanimous / included,
        "per_label": per_label,
    }


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def fleiss_csv(report: FleissReport) -> str:
    """Summary rows plus one row per label, undefined named."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(["kind", "measure", "value", "share"])
    summary: list[tuple[str, str]] = [
        ("included_tasks", str(report["included_tasks"])),
        ("fewer_than_three", str(report["fewer_than_three"])),
        ("excluded_tasks", str(report["excluded_tasks"])),
        ("assignments", str(report["assignments"])),
        ("observed_agreement", _fmt(report["observed"])),
        ("median_task_agreement", _fmt(report["median_task_agreement"])),
        ("expected_agreement", _fmt(report["expected"])),
        ("fleiss_kappa", _fmt(report["kappa"])),
        ("categories", str(report["categories"])),
        ("randolph_free_marginal_kappa", _fmt(report["randolph_kappa"])),
        (
            "conger_panel_labelers",
            "undefined"
            if report["conger_panel_labelers"] is None
            else str(report["conger_panel_labelers"]),
        ),
        ("conger_expected_agreement", _fmt(report["conger_expected"])),
        ("conger_kappa", _fmt(report["conger_kappa"])),
        (
            "light_pairs",
            "undefined"
            if report["light_pairs"] is None
            else str(report["light_pairs"]),
        ),
        ("light_kappa", _fmt(report["light_kappa"])),
        ("unanimous_tasks", str(report["unanimous_tasks"])),
        ("unanimous_share", _fmt(report["unanimous_share"])),
    ]
    for measure, value in summary:
        writer.writerow(["summary", measure, value, ""])
    for row in report["per_label"]:
        writer.writerow(
            [
                "label",
                _csv_cell(row["label"]),
                row["assignments"],
                _fmt(row["share"]),
            ]
        )
    return out.getvalue()
