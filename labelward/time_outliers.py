"""Lead-time outliers at the lead's factor over the batch median.

An imported Label Studio annotation carries ``lead_time``: the
seconds the labeler spent, kept in the annotation extra. Over the
batch's current answers with a recorded time, the median recorded
seconds is the yardstick. The lead enters a factor above 1; there
is no default and no sourced value, so nothing is listed or
exported before the choice. An answer strictly over factor x
median is a slow outlier, one strictly under median / factor is a
fast outlier; exactly at either bound is not an outlier. Answers
with no recorded time are counted beside, never guessed. No timed
answers leaves the median undefined, and a zero median lists no
rows: a ratio to it would not be a number, never infinite.
Excluded and gold tasks never enter; the caller passes real,
non-excluded current answers only.
"""

import io
import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from typing import TypedDict

from .csv_writer import csv_writer
from .import_common_fields import required
from .store_common import StoreError, _csv_cell


class TimeOutlierRow(TypedDict):
    """One outlying answer: its recorded time against the median."""

    item_id: int
    external_id: str
    labeler_name: str
    direction: str
    seconds: Decimal
    ratio: Decimal


class TimeOutliersReport(TypedDict):
    """Factor, median, counts, and the outlier rows."""

    factor: Decimal
    median_seconds: Decimal | None
    answered: int
    timed: int
    untimed: int
    slow: int
    fast: int
    rows: list[TimeOutlierRow]


class TimedAnswer(TypedDict):
    """A current answer and its recorded seconds, if any."""

    item_id: int
    external_id: str
    labeler_name: str
    seconds: Decimal | None


def parse_factor(text: str | None) -> Decimal:
    """The lead's outlier factor, a plain number above 1, no default."""
    if text is None or not text.strip():
        raise StoreError(
            "choose an outlier factor first; there is no default "
            "and nothing was listed or exported"
        )
    cleaned = text.strip()
    if (
        not re.fullmatch(r"\d+(?:\.\d+)?|\.\d+", cleaned)
        or len(cleaned.replace(".", "")) > 18
    ):
        raise StoreError(
            f"outlier factor {cleaned!r} is not a plain number "
            "above 1; nothing was listed or exported"
        )
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise StoreError(
            f"outlier factor {cleaned!r} is not a number; "
            "nothing was listed or exported"
        ) from None
    if value <= 1:
        raise StoreError(
            f"outlier factor {cleaned!r} is not above 1, so it "
            "would flag ordinary answers; nothing was listed "
            "or exported"
        )
    return value


def _median(values: list[Decimal]) -> Decimal:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def time_outliers_report(
    answers: Iterable[TimedAnswer], factor: Decimal
) -> TimeOutliersReport:
    """Outliers against the median recorded time, at the factor.

    Slow rows first, largest ratio first; then fast rows,
    smallest ratio first, so the most extreme work leads.
    """
    answer_list = list(answers)
    timed = [a for a in answer_list if a["seconds"] is not None]
    median = (
        _median([a["seconds"] for a in timed if a["seconds"] is not None])
        if timed
        else None
    )
    rows: list[TimeOutlierRow] = []
    if median is not None and median > 0:
        slow_bound = factor * median
        fast_bound = median / factor
        for answer in timed:
            seconds = required(answer["seconds"], "recorded lead time")
            if seconds > slow_bound:
                direction = "slow"
            elif seconds < fast_bound:
                direction = "fast"
            else:
                continue
            rows.append(
                {
                    "item_id": answer["item_id"],
                    "external_id": answer["external_id"],
                    "labeler_name": answer["labeler_name"],
                    "direction": direction,
                    "seconds": seconds,
                    "ratio": seconds / median,
                }
            )
        rows.sort(
            key=lambda r: (
                0 if r["direction"] == "slow" else 1,
                -r["ratio"] if r["direction"] == "slow" else r["ratio"],
                r["external_id"],
            )
        )
    return {
        "factor": factor,
        "median_seconds": median,
        "answered": len(answer_list),
        "timed": len(timed),
        "untimed": len(answer_list) - len(timed),
        "slow": sum(1 for r in rows if r["direction"] == "slow"),
        "fast": sum(1 for r in rows if r["direction"] == "fast"),
        "rows": rows,
    }


def time_outliers_csv(report: TimeOutliersReport) -> str:
    """The outlier rows as CSV, factor and median on every row."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "external_id",
            "labeler",
            "direction",
            "seconds",
            "median_seconds",
            "factor",
            "ratio_to_median",
        ]
    )
    median = report["median_seconds"]
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["external_id"]),
                _csv_cell(row["labeler_name"]),
                row["direction"],
                f"{row['seconds']:.4f}",
                "undefined" if median is None else f"{median:.4f}",
                f"{report['factor']:f}",
                f"{row['ratio']:.4f}",
            ]
        )
    return out.getvalue()
