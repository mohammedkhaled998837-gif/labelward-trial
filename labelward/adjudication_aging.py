"""Disagreement aging: how long blocking disagreements have waited.

A disagreement is known from the latest current answer that made
the answers differ (the same disagreement_since triage shows).
Age is whole days from that date to an as-of date the lead enters:
there is no default as-of and no sourced SLA band, so no age is
called late here — the lead reads the ages and judges. The lead
may also enter her own maximum wait in whole days; only then is a
row named within or over that maximum, with the days over. No
maximum is preselected or invented. A disagreement dated after
the as-of is future-dated, counted and named, never clamped to
zero, and stays out of the within/over share. First and third
quartiles and their interquartile range of the same signed ages
use the inclusive linear-interpolation definition (Hyndman & Fan
1996, type 7, https://doi.org/10.1080/00031305.1996.10473566):
sorted position 1 + (n - 1) * p for p = 0.25 / 0.75, IQR = Q3-Q1.
With nothing blocking (or no maximum), oldest, median, mean,
quartiles, IQR, median absolute deviation (MAD: the median of
|age - median age| over the same signed ages, Rousseeuw & Croux
1993, Alternatives to the Median Absolute Deviation, Journal of
the American Statistical Association 88(424), 1273-1283), the age
range (oldest signed age minus youngest signed age), and the
share within are undefined, never 0; one age has Q1 = Q3 = that
age and a real IQR, MAD, and range of 0.
"""

import datetime
import re
from decimal import ROUND_HALF_UP, Decimal
from statistics import mean, median
from typing import TypedDict

from .store_common import StoreError, _csv_cell, csv_text
from .store_quality_types import QualityReportRow
from .triage import triage_report


class AgingRow(TypedDict):
    """One blocking disagreement and its age in whole days."""

    rank: int
    item_id: int
    external_id: str
    content: str
    answers: str
    label_pair: str
    disagreement_since: str
    age_days: int
    verdict: str
    days_over: int


class AgingReport(TypedDict):
    """Blocking disagreements aged at the lead's as-of, oldest first."""

    as_of: str | None
    blocking_count: int
    rows: list[AgingRow]
    oldest_age_days: int | None
    median_age_days: float | None
    mean_age_days: float | None
    age_q1_days: float | None
    age_q3_days: float | None
    age_iqr_days: float | None
    age_mad_days: float | None
    age_range_days: int | None
    future_dated: int
    max_wait_days: int | None
    within_count: int
    over_count: int
    percent_within: Decimal | None


def age_quartiles(
    ages: list[int],
) -> tuple[float, float, float] | None:
    """Q1, Q3, and IQR of signed ages, Hyndman & Fan type 7.

    Inclusive linear interpolation at sorted position
    1 + (n - 1) * p. Empty is undefined; one age gives a real
    IQR of 0.
    """
    if not ages:
        return None
    ordered = sorted(ages)

    def quantile(p: float) -> float:
        position = 1 + (len(ordered) - 1) * p
        lower = int(position)
        fraction = position - lower
        if fraction == 0 or lower >= len(ordered):
            return float(ordered[lower - 1])
        return ordered[lower - 1] + fraction * (ordered[lower] - ordered[lower - 1])

    q1 = quantile(0.25)
    q3 = quantile(0.75)
    return q1, q3, q3 - q1


def age_mad(ages: list[int]) -> float | None:
    """Median absolute deviation of signed ages, in days.

    median(|age - median age|), Rousseeuw & Croux 1993. Empty is
    undefined; one age gives a real MAD of 0.
    """
    if not ages:
        return None
    centre = float(median(ages))
    return float(median([abs(age - centre) for age in ages]))


def age_range(ages: list[int]) -> int | None:
    """Range of signed ages in days: oldest minus youngest.

    Empty is undefined; one age gives a real range of 0.
    Future-dated ages keep their negative sign in the same
    population as the median, mean, quartiles, and MAD.
    """
    if not ages:
        return None
    return max(ages) - min(ages)


def checked_as_of(value: str | None) -> datetime.date | None:
    """The lead's as-of date, or a named refusal.

    Absence is not an error: the screen shows the blocking count
    and asks. A written value must be a real YYYY-MM-DD date.
    """
    if value is None or not value.strip():
        return None
    text = value.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise StoreError(
            f"as-of date {value!r} is not YYYY-MM-DD; nothing was aged or exported"
        )
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise StoreError(
            f"as-of date {value!r} is not a real date; nothing was aged or exported"
        ) from None


def checked_max_wait(value: str | None) -> int | None:
    """The lead's maximum wait in whole days, or a named refusal.

    Absence is not an error: no row is called within or over.
    A written value must be a whole number of days, zero or more.
    """
    if value is None or not value.strip():
        return None
    text = value.strip()
    if not re.fullmatch(r"\d+", text):
        raise StoreError(
            f"maximum wait {value!r} is not a whole number of days "
            "zero or more; nothing was aged or exported"
        )
    # Leading zeros (either digit set) are padding, not size.
    # What remains is the size; more than 18 significant digits
    # is no wait in days and is refused by name instead of
    # crashing int conversion. Arabic-Indic digits stay readable.
    significant = text.lstrip("0\u0660")
    if len(significant) > 18:
        raise StoreError(
            f"maximum wait has {len(significant)} digits, too large "
            "for a wait in days; nothing was aged or exported"
        )
    return int(significant or "0")


def aging_report(
    quality: QualityReportRow,
    as_of: datetime.date | None,
    max_wait_days: int | None = None,
) -> AgingReport:
    """Age the blocking disagreements, oldest first, at as_of."""
    triage = triage_report(quality, "oldest")
    if as_of is None:
        return {
            "as_of": None,
            "blocking_count": triage["blocking_count"],
            "rows": [],
            "oldest_age_days": None,
            "median_age_days": None,
            "mean_age_days": None,
            "age_q1_days": None,
            "age_q3_days": None,
            "age_iqr_days": None,
            "age_mad_days": None,
            "age_range_days": None,
            "future_dated": 0,
            "max_wait_days": max_wait_days,
            "within_count": 0,
            "over_count": 0,
            "percent_within": None,
        }
    rows: list[AgingRow] = []
    for row in triage["rows"]:
        since = datetime.date.fromisoformat(row["disagreement_since"][:10])
        age = (as_of - since).days
        if age < 0:
            verdict, days_over = "future-dated", 0
        elif max_wait_days is None:
            verdict, days_over = "no maximum entered", 0
        elif age > max_wait_days:
            verdict, days_over = "over maximum", age - max_wait_days
        else:
            verdict, days_over = "within maximum", 0
        rows.append(
            {
                "rank": row["rank"],
                "item_id": row["item_id"],
                "external_id": row["external_id"],
                "content": row["content"],
                "answers": row["answers"],
                "label_pair": row["label_pair"],
                "disagreement_since": row["disagreement_since"],
                "age_days": age,
                "verdict": verdict,
                "days_over": days_over,
            }
        )
    ages = [row["age_days"] for row in rows]
    within = sum(1 for row in rows if row["verdict"] == "within maximum")
    over = sum(1 for row in rows if row["verdict"] == "over maximum")
    judged = within + over
    percent = (
        (Decimal(within) * 100 / Decimal(judged)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if judged
        else None
    )
    quartiles = age_quartiles(ages)
    return {
        "as_of": as_of.isoformat(),
        "blocking_count": triage["blocking_count"],
        "rows": rows,
        "oldest_age_days": max(ages) if ages else None,
        "median_age_days": float(median(ages)) if ages else None,
        "mean_age_days": float(mean(ages)) if ages else None,
        "age_q1_days": quartiles[0] if quartiles else None,
        "age_q3_days": quartiles[1] if quartiles else None,
        "age_iqr_days": quartiles[2] if quartiles else None,
        "age_mad_days": age_mad(ages),
        "age_range_days": age_range(ages),
        "future_dated": sum(1 for age in ages if age < 0),
        "max_wait_days": max_wait_days,
        "within_count": within,
        "over_count": over,
        "percent_within": percent,
    }


AGING_CSV_TAIL_HEADER = [
    "as_of",
    "blocking_count",
    "disagreement_since",
    "age_days",
    "max_wait_days",
    "verdict",
    "days_over",
    "within_count",
    "over_count",
    "percent_within",
    "age_q1_days",
    "age_q3_days",
    "age_iqr_days",
    "age_mad_days",
    "age_range_days",
    "label_pair",
    "answers",
    "content",
]


def aging_csv_tail(
    row: AgingRow,
    as_of: str,
    blocking_count: int,
    max_wait_days: int | None,
    within_count: int,
    over_count: int,
    percent_text: str,
    verdict: object,
    quartiles: tuple[float, float, float] | None = None,
    mad: float | None = None,
    span: int | None = None,
) -> list[object]:
    """The aging fields every aging CSV row ends with, after its
    own leading rank/task columns."""
    return [
        as_of,
        blocking_count,
        row["disagreement_since"],
        row["age_days"],
        "" if max_wait_days is None else max_wait_days,
        verdict,
        row["days_over"],
        within_count,
        over_count,
        percent_text,
        "" if quartiles is None else f"{quartiles[0]:.2f}",
        "" if quartiles is None else f"{quartiles[1]:.2f}",
        "" if quartiles is None else f"{quartiles[2]:.2f}",
        "" if mad is None else f"{mad:.2f}",
        "" if span is None else span,
        _csv_cell(row["label_pair"]),
        _csv_cell(row["answers"]),
        _csv_cell(row["content"]),
    ]


def aging_csv(report: AgingReport) -> str:
    """The aged queue as CSV, as-of named on every row."""
    as_of = report["as_of"]
    if as_of is None:
        raise StoreError(
            "enter an as-of date first (?as_of=YYYY-MM-DD); "
            "there is no default and nothing was exported"
        )
    return csv_text(
        ["rank", "external_id", "item_id", *AGING_CSV_TAIL_HEADER],
        (
            [
                row["rank"],
                _csv_cell(row["external_id"]),
                row["item_id"],
                *aging_csv_tail(
                    row,
                    as_of,
                    report["blocking_count"],
                    report["max_wait_days"],
                    report["within_count"],
                    report["over_count"],
                    ""
                    if report["percent_within"] is None
                    else format(report["percent_within"], "f"),
                    row["verdict"],
                    age_quartiles([item["age_days"] for item in report["rows"]]),
                    report["age_mad_days"],
                    report["age_range_days"],
                ),
            ]
            for row in report["rows"]
        ),
        lineterminator="\n",
    )
