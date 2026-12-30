"""Error-cause counts by ISO week, from adjudications.

An error is an original answer that differs from the final label
(the Repeated errors definition). The cause is the one the lead
recorded for that labeler's pattern; an error whose pattern has no
recorded cause counts as ``uncategorised``, named, never dropped.
Each error is dated by its adjudication: the ISO week (Monday
start, ``YYYY-Www``) of the day the adjudication was recorded, so
the lead sees whether a cause is rising or falling week by week.
Errors on tasks with no adjudication date are counted beside the
weeks, never guessed into one. Excluded and gold tasks never
enter; the caller passes real adjudicated errors only.

Beside the weeks, causes are Pareto-ranked over the dated errors:
largest count first (ties by name), each with its share percent
of the dated total and the cumulative percent, as in the Pareto
chart of Juran & De Feo, Juran's Quality Handbook. The cumulative
is computed from exact counts, so the last cause reaches 100.00.
No 80/20 cutoff or vital-few verdict is applied; none is sourced
as a rule for this team. With no dated errors the ranking is
empty, never an invented 0 percent.

Each cause also carries its share percent of its own week's
dated errors beside the count, so a cause taking over a week is
visible even when its share over all dated errors is unchanged.
A listed week always has dated errors, so the share is defined;
a cause absent that week is a real 0.00 percent.

Beside the ranking, the concentration of the dated errors over
causes is the Herfindahl-Hirschman index: the sum of the squared
cause shares as fractions (0 to 1), as in the index of
Herfindahl (1950) and Hirschman (1945)
(https://www.justice.gov/atr/herfindahl-hirschman-index). One
cause only is a real 1.0000; with no dated errors it is
undefined, never an invented 0. No concentrated/not-concentrated
band is applied; none is sourced as a rule for this team.

Beside the weekly totals, the median weekly dated errors is the
middle listed-week total (the mean of the two middle totals for
an even count of listed weeks), after NIST/SEMATECH e-Handbook
1.3.5.1 (https://www.itl.nist.gov/div898/handbook/eda/section3/
eda351.htm). Only weeks with dated errors are listed, so an
unlisted calendar week is not counted as a zero week, and
not-dated errors never enter. With no listed week it is
undefined, never 0; no weekly-error target is sourced, so none
is applied.
"""

import datetime
import io
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

UNCATEGORISED = "uncategorised"


class TrendCauseRow(TypedDict):
    cause: str
    count: int
    week_share_percent: Decimal


class TrendWeekRow(TypedDict):
    week: str
    week_start: str
    total: int
    causes: list[TrendCauseRow]


class ParetoCauseRow(TypedDict):
    cause: str
    count: int
    share_percent: Decimal
    cumulative_percent: Decimal


class ErrorTrendReport(TypedDict):
    weeks: list[TrendWeekRow]
    causes: list[str]
    total_errors: int
    uncategorised: int
    not_dated: int
    pareto: list[ParetoCauseRow]
    cause_concentration: Decimal | None
    median_weekly_errors: Decimal | None


def trend_report(
    errors: Iterable[tuple[datetime.date | None, str | None]],
) -> ErrorTrendReport:
    """errors: (adjudication date or None, recorded cause or None)."""
    by_week: dict[str, dict[str, int]] = {}
    starts: dict[str, datetime.date] = {}
    total = 0
    uncategorised = 0
    not_dated = 0
    for when, cause in errors:
        name = cause or UNCATEGORISED
        if when is None:
            not_dated += 1
            continue
        iso = when.isocalendar()
        week = f"{iso.year}-W{iso.week:02d}"
        starts[week] = when - datetime.timedelta(days=when.weekday())
        counts = by_week.setdefault(week, {})
        counts[name] = counts.get(name, 0) + 1
        total += 1
        if cause is None:
            uncategorised += 1
    weeks: list[TrendWeekRow] = []
    all_causes: set[str] = set()
    for week in sorted(by_week, key=lambda w: starts[w]):
        counts = by_week[week]
        all_causes.update(counts)
        week_total = sum(counts.values())
        weeks.append(
            {
                "week": week,
                "week_start": starts[week].isoformat(),
                "total": week_total,
                "causes": [
                    {
                        "cause": cause,
                        "count": counts[cause],
                        "week_share_percent": _percent(counts[cause], week_total),
                    }
                    for cause in sorted(counts, key=str.casefold)
                ],
            }
        )
    totals: dict[str, int] = {}
    for week_row in weeks:
        for row in week_row["causes"]:
            totals[row["cause"]] = totals.get(row["cause"], 0) + row["count"]
    pareto: list[ParetoCauseRow] = []
    running = 0
    for cause in sorted(totals, key=lambda c: (-totals[c], c.casefold())):
        running += totals[cause]
        pareto.append(
            {
                "cause": cause,
                "count": totals[cause],
                "share_percent": _percent(totals[cause], total),
                "cumulative_percent": _percent(running, total),
            }
        )
    return {
        "weeks": weeks,
        "causes": sorted(all_causes, key=str.casefold),
        "total_errors": total,
        "uncategorised": uncategorised,
        "not_dated": not_dated,
        "pareto": pareto,
        "cause_concentration": _concentration(totals, total),
        "median_weekly_errors": _median_weekly_errors(weeks),
    }


def _median_weekly_errors(weeks: list[TrendWeekRow]) -> Decimal | None:
    """Middle listed-week total; undefined with no listed week."""
    if not weeks:
        return None
    ordered = sorted(week["total"] for week in weeks)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        median = Decimal(ordered[middle])
    else:
        median = (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2
    return median.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _concentration(totals: dict[str, int], total: int) -> Decimal | None:
    if not total:
        return None
    squared = sum(count * count for count in totals.values())
    return (Decimal(squared) / Decimal(total * total)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def _percent(part: int, total: int) -> Decimal:
    return (Decimal(part) * 100 / Decimal(total)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def trend_csv(report: ErrorTrendReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "week",
            "week_start",
            "cause",
            "count",
            "week_total",
            "cause_total",
            "cause_share_percent",
            "cause_cumulative_percent",
            "cause_week_share_percent",
            "cause_concentration_hhi",
            "median_weekly_errors",
        ]
    )
    ranked = {row["cause"]: row for row in report["pareto"]}
    for week in report["weeks"]:
        for row in week["causes"]:
            cause = ranked[row["cause"]]
            writer.writerow(
                [
                    week["week"],
                    week["week_start"],
                    _csv_cell(row["cause"]),
                    row["count"],
                    week["total"],
                    cause["count"],
                    format(cause["share_percent"], "f"),
                    format(cause["cumulative_percent"], "f"),
                    format(row["week_share_percent"], "f"),
                    format(report["cause_concentration"], "f")
                    if report["cause_concentration"] is not None
                    else "",
                    format(report["median_weekly_errors"], "f")
                    if report["median_weekly_errors"] is not None
                    else "",
                ]
            )
    return out.getvalue()
