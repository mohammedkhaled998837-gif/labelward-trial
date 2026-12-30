"""Labeler throughput from recorded lead times.

An imported Label Studio annotation carries ``lead_time``: the
seconds the labeler spent, kept in the annotation extra. Per
labeler this counts current answers, how many carry a recorded
time, and the total, mean, median, Tukey trimean, median absolute
deviation, first and third quartiles, interquartile range, fastest
and slowest recorded seconds, and their range (slowest - fastest;
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.6 Measures
of Scale, largest minus smallest) of recorded seconds. The median
absolute deviation is the unscaled
median(|x_i - median(x)|) over recorded seconds (Hampel 1974,
Journal of the American Statistical Association 69, 383-393,
https://doi.org/10.1080/01621459.1974.10482962); no scaling factor
and no fast/slow band applies. The trimean is
(Q1 + 2*median + Q3) / 4 (Tukey 1977, Exploratory Data
Analysis), with no fast/slow band. Quartiles use inclusive
linear interpolation at sorted position ``1 + (n - 1) * p``
(Hyndman and Fan 1996, type 7); the interquartile range is
Q3 - Q1, with no fast/slow band. Tasks per
hour is timed answers x 3600 / total recorded seconds. Answers with
no recorded time are counted beside, never guessed; no recorded
times, or a zero total, makes the rate undefined (None, shown as
"undefined"), never 0 or infinite. Excluded and gold tasks never
enter; the caller passes real, non-excluded current answers only.
"""

import io
import math
from collections.abc import Iterable
from decimal import Decimal, localcontext
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell
from .store_wages_money import exact_difference, exact_sum


class ThroughputLabelerRow(TypedDict):
    labeler_id: int
    labeler_name: str
    answered: int
    timed: int
    untimed: int
    total_seconds: Decimal
    mean_seconds: Decimal | None
    median_seconds: Decimal | None
    trimean_seconds: Decimal | None
    median_absolute_deviation_seconds: Decimal | None
    first_quartile_seconds: Decimal | None
    third_quartile_seconds: Decimal | None
    interquartile_range_seconds: Decimal | None
    fastest_seconds: Decimal | None
    slowest_seconds: Decimal | None
    range_seconds: Decimal | None
    tasks_per_hour: Decimal | None


class ThroughputReport(TypedDict):
    labelers: list[ThroughputLabelerRow]


def _median(values: list[Decimal]) -> Decimal:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    with localcontext() as context:
        context.prec = 50
        return exact_sum([ordered[middle - 1], ordered[middle]]) / 2


def _quartile(values: list[Decimal], fraction: Decimal) -> Decimal:
    """Inclusive linear interpolation (Hyndman and Fan type 7)."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    with localcontext() as context:
        context.prec = 50
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def throughput_report(
    roster: Iterable[tuple[int, str]],
    answers: Iterable[tuple[int, str, float | None]],
) -> ThroughputReport:
    """answers: (labeler_id, labeler_name, recorded seconds or None)."""
    names: dict[int, str] = dict(roster)
    answered: dict[int, int] = {}
    times: dict[int, list[Decimal]] = {}
    for labeler_id in names:
        answered[labeler_id] = 0
        times[labeler_id] = []
    for labeler_id, name, seconds in answers:
        names.setdefault(labeler_id, name)
        answered.setdefault(labeler_id, 0)
        times.setdefault(labeler_id, [])
        answered[labeler_id] += 1
        if seconds is not None and math.isfinite(seconds) and seconds >= 0:
            times[labeler_id].append(Decimal(str(seconds)))
    labelers: list[ThroughputLabelerRow] = []
    for labeler_id in sorted(names, key=lambda i: names[i].casefold()):
        recorded = times[labeler_id]
        total = exact_sum(recorded)
        median = _median(recorded) if recorded else None
        first_quartile = _quartile(recorded, Decimal("0.25")) if recorded else None
        third_quartile = _quartile(recorded, Decimal("0.75")) if recorded else None
        with localcontext() as context:
            context.prec = 50
            mean = total / len(recorded) if recorded else None
            trimean = (
                (first_quartile + 2 * median + third_quartile) / 4
                if median is not None
                and first_quartile is not None
                and third_quartile is not None
                else None
            )
            interquartile = (
                third_quartile - first_quartile
                if first_quartile is not None and third_quartile is not None
                else None
            )
            spread = max(recorded) - min(recorded) if recorded else None
            rate = (
                Decimal(len(recorded) * 3600) / total
                if recorded and total > 0
                else None
            )
        labelers.append(
            {
                "labeler_id": labeler_id,
                "labeler_name": names[labeler_id],
                "answered": answered[labeler_id],
                "timed": len(recorded),
                "untimed": answered[labeler_id] - len(recorded),
                # Printed at four places everywhere, and the print
                # sheet's total recorded seconds sums these lines:
                # round the line itself so printed lines add to the
                # printed total. Mean/median/rate keep the raw total.
                "total_seconds": (
                    total.quantize(Decimal("0.0001"))
                    if abs(total) < Decimal("1e20")
                    else total
                ),
                "mean_seconds": mean,
                "median_seconds": median,
                "trimean_seconds": trimean,
                "median_absolute_deviation_seconds": (
                    _median(
                        [abs(exact_difference(value, median)) for value in recorded]
                    )
                    if median is not None
                    else None
                ),
                "first_quartile_seconds": first_quartile,
                "third_quartile_seconds": third_quartile,
                "interquartile_range_seconds": interquartile,
                "fastest_seconds": min(recorded) if recorded else None,
                "slowest_seconds": max(recorded) if recorded else None,
                "range_seconds": spread,
                "tasks_per_hour": rate,
            }
        )
    return {"labelers": labelers}


def _seconds(value: Decimal | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def throughput_csv(report: ThroughputReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "labeler",
            "answered",
            "timed",
            "untimed",
            "total_seconds",
            "mean_seconds",
            "median_seconds",
            "trimean_seconds",
            "median_absolute_deviation_seconds",
            "first_quartile_seconds",
            "third_quartile_seconds",
            "interquartile_range_seconds",
            "fastest_seconds",
            "slowest_seconds",
            "range_seconds",
            "tasks_per_hour",
        ]
    )
    for row in report["labelers"]:
        writer.writerow(
            [
                _csv_cell(row["labeler_name"]),
                row["answered"],
                row["timed"],
                row["untimed"],
                f"{row['total_seconds']:.4f}",
                _seconds(row["mean_seconds"]),
                _seconds(row["median_seconds"]),
                _seconds(row["trimean_seconds"]),
                _seconds(row["median_absolute_deviation_seconds"]),
                _seconds(row["first_quartile_seconds"]),
                _seconds(row["third_quartile_seconds"]),
                _seconds(row["interquartile_range_seconds"]),
                _seconds(row["fastest_seconds"]),
                _seconds(row["slowest_seconds"]),
                _seconds(row["range_seconds"]),
                _seconds(row["tasks_per_hour"]),
            ]
        )
    return out.getvalue()
