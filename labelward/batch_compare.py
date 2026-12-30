"""Batch compare: two batches' quality side by side.

The lead picks the left and right batch explicitly; nothing is
preselected and no winner is declared. Every number comes from
the existing per-batch quality report — agreement is agreed over
compared double-labeled tasks, kappa is Cohen's kappa (Cohen
1960, https://doi.org/10.1177/001316446002000104) for the single
labeler pair when there is exactly one, alpha is Krippendorff's
alpha, final share is final tasks over all tasks, and
adjudication share is adjudications over all tasks, and open
rework share is open rework over all tasks. Beside the pair
count, each side shows the median compared tasks per labeler
pair in that batch (`median_compare_compared_per_pair`): the
middle per-pair compared count, or the mean of the two middle
counts for an even pair count, each compared pair weighted
equally, exact Fraction (median definition: NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location, https://www.itl.nist.gov/div898/handbook/prc/section1/prc151.htm).
A pair that never compared is not in the register and is not
invented as a zero; a batch with no compared pair is undefined,
never 0, and no typical compared count is imposed. A zero
denominator or no variation is undefined, never 0, and a
difference against an undefined side is undefined too.
Difference is right minus left.
"""

import io
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_common import _csv_cell


class CompareSide(TypedDict):
    batch_id: int
    name: str
    tasks: int
    agreed: int
    compared: int
    agreement_percent: Decimal | None
    kappa: float | None
    alpha: float | None
    final: int
    final_percent: Decimal | None
    no_final: int
    adjudications: int
    adjudication_percent: Decimal | None
    open_rework: int
    open_rework_percent: Decimal | None
    pairs: int
    median_compare_compared_per_pair: Fraction | None


class CompareDifference(TypedDict):
    tasks: int
    agreed: int
    compared: int
    agreement_percent: Decimal | None
    kappa: float | None
    alpha: float | None
    final: int
    final_percent: Decimal | None
    no_final: int
    adjudications: int
    adjudication_percent: Decimal | None
    open_rework: int
    open_rework_percent: Decimal | None
    pairs: int
    median_compare_compared_per_pair: Fraction | None


class CompareReport(TypedDict):
    left: CompareSide
    right: CompareSide
    difference: CompareDifference


def _percent_of(part: int, whole: int) -> Decimal | None:
    if whole == 0:
        return None
    return (Decimal(part) * 100 / Decimal(whole)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def agreement_percent(agreed: int, compared: int) -> Decimal | None:
    return _percent_of(agreed, compared)


def final_percent(final: int, tasks: int) -> Decimal | None:
    """Final tasks as a percent of all tasks; undefined at 0 tasks."""
    return _percent_of(final, tasks)


def adjudication_percent(adjudications: int, tasks: int) -> Decimal | None:
    """Adjudications as a percent of all tasks; undefined at 0 tasks."""
    return _percent_of(adjudications, tasks)


def open_rework_percent(open_rework: int, tasks: int) -> Decimal | None:
    """Open rework as a percent of all tasks; undefined at 0 tasks."""
    return _percent_of(open_rework, tasks)


def median_compare_compared_per_pair(
    compared_counts: Iterable[int],
) -> Fraction | None:
    """Median compared-task count per compared labeler pair.

    The middle count, or the mean of the two middle counts for
    an even pair count, each pair weighted equally, exact
    Fraction (NIST/SEMATECH e-Handbook 1.3.5.1). No compared
    pair at all is None, never zero.
    """
    counts = sorted(compared_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def compare_report(left: CompareSide, right: CompareSide) -> CompareReport:
    def percent_diff(
        left_value: Decimal | None, right_value: Decimal | None
    ) -> Decimal | None:
        if left_value is None or right_value is None:
            return None
        return right_value - left_value

    def float_diff(left_value: float | None, right_value: float | None) -> float | None:
        if left_value is None or right_value is None:
            return None
        return right_value - left_value

    return {
        "left": left,
        "right": right,
        "difference": {
            "tasks": right["tasks"] - left["tasks"],
            "agreed": right["agreed"] - left["agreed"],
            "compared": right["compared"] - left["compared"],
            "agreement_percent": percent_diff(
                left["agreement_percent"], right["agreement_percent"]
            ),
            "kappa": float_diff(left["kappa"], right["kappa"]),
            "alpha": float_diff(left["alpha"], right["alpha"]),
            "final": right["final"] - left["final"],
            "final_percent": percent_diff(
                left["final_percent"], right["final_percent"]
            ),
            "no_final": right["no_final"] - left["no_final"],
            "adjudications": right["adjudications"] - left["adjudications"],
            "adjudication_percent": percent_diff(
                left["adjudication_percent"], right["adjudication_percent"]
            ),
            "open_rework": right["open_rework"] - left["open_rework"],
            "open_rework_percent": percent_diff(
                left["open_rework_percent"], right["open_rework_percent"]
            ),
            "pairs": right["pairs"] - left["pairs"],
            "median_compare_compared_per_pair": (
                None
                if left["median_compare_compared_per_pair"] is None
                or right["median_compare_compared_per_pair"] is None
                else right["median_compare_compared_per_pair"]
                - left["median_compare_compared_per_pair"]
            ),
        },
    }


def _percent_text(value: Decimal | None) -> str:
    return "undefined" if value is None else format(value, "f")


def _float_text(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _median_text(value: Fraction | None) -> str:
    if value is None:
        return "undefined"
    return exact_decimal_text(value)


def compare_csv(report: CompareReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "side",
            "batch_id",
            "batch_name",
            "tasks",
            "agreed",
            "compared",
            "agreement_percent",
            "kappa",
            "alpha",
            "final",
            "final_percent",
            "no_final",
            "adjudications",
            "adjudication_percent",
            "open_rework",
            "open_rework_percent",
            "pairs",
            "median_compare_compared_per_pair",
        ]
    )
    for side_name in ("left", "right"):
        side = report[side_name]
        writer.writerow(
            [
                side_name,
                side["batch_id"],
                _csv_cell(side["name"]),
                side["tasks"],
                side["agreed"],
                side["compared"],
                _percent_text(side["agreement_percent"]),
                _float_text(side["kappa"]),
                _float_text(side["alpha"]),
                side["final"],
                _percent_text(side["final_percent"]),
                side["no_final"],
                side["adjudications"],
                _percent_text(side["adjudication_percent"]),
                side["open_rework"],
                _percent_text(side["open_rework_percent"]),
                side["pairs"],
                _median_text(side["median_compare_compared_per_pair"]),
            ]
        )
    diff = report["difference"]
    writer.writerow(
        [
            "difference_right_minus_left",
            "",
            "",
            diff["tasks"],
            diff["agreed"],
            diff["compared"],
            _percent_text(diff["agreement_percent"]),
            _float_text(diff["kappa"]),
            _float_text(diff["alpha"]),
            diff["final"],
            _percent_text(diff["final_percent"]),
            diff["no_final"],
            diff["adjudications"],
            _percent_text(diff["adjudication_percent"]),
            diff["open_rework"],
            _percent_text(diff["open_rework_percent"]),
            diff["pairs"],
            _median_text(diff["median_compare_compared_per_pair"]),
        ]
    )
    return out.getvalue()
