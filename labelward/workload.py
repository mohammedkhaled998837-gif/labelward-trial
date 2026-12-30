"""Assigned vs completed workload per labeler, across batches.

The cohort is the assignments created inside the date range the
lead declares: assigned counts them, completed counts the ones
whose current status is submitted, and pending, rework, and
cancelled name the rest, so the four always add up to assigned.
Completion percent is completed / assigned; a labeler with no
assignments in the range is undefined, never 0. Overall
completion pools every assignment, and beside it the median
labeler completion is the middle per-labeler percent (the mean
of the two middle percents for an even count, the type 7
quantile at p = 0.5 of Hyndman and Fan 1996, The American
Statistician 50(4), 361-365) over labelers with assignments in
the range only, so one large assignment load cannot hide the
typical labeler. Both are undefined when nobody was assigned.
There is no
default range and no sourced workload target, so nothing is
shown or exported before the lead declares the range and no
verdict is computed. Gold and excluded tasks never enter; the
caller passes real assignment counts only.
"""

import io
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class WorkloadBatchRow(TypedDict):
    batch: str
    assigned: int
    completed: int
    pending: int
    rework: int
    cancelled: int
    completion_percent: float | None


class WorkloadLabelerRow(TypedDict):
    labeler: str
    assigned: int
    completed: int
    pending: int
    rework: int
    cancelled: int
    completion_percent: float | None
    batches: list[WorkloadBatchRow]


class WorkloadReport(TypedDict):
    start: str
    end: str
    assigned: int
    completed: int
    completion_percent: float | None
    median_labeler_completion_percent: float | None
    median_labeler_completion_labelers: int
    rows: list[WorkloadLabelerRow]


def _percent(completed: int, assigned: int) -> float | None:
    if not assigned:
        return None
    return completed * 100.0 / assigned


def _median_percent(rows: list[WorkloadLabelerRow]) -> tuple[float | None, int]:
    shares = sorted(
        Fraction(row["completed"], row["assigned"]) for row in rows if row["assigned"]
    )
    if not shares:
        return None, 0
    middle = len(shares) // 2
    if len(shares) % 2:
        median = shares[middle]
    else:
        median = (shares[middle - 1] + shares[middle]) / 2
    return float(median * 100), len(shares)


def workload_report(
    start: str,
    end: str,
    labelers: list[str],
    counts: list[tuple[str, str, str, int]],
) -> WorkloadReport:
    """counts: (labeler, batch, assignment status, count) in range."""
    per_labeler: dict[str, dict[str, dict[str, int]]] = {name: {} for name in labelers}
    for labeler, batch, status, count in counts:
        batches = per_labeler.setdefault(labeler, {})
        by_status = batches.setdefault(batch, {})
        by_status[status] = by_status.get(status, 0) + count
    rows: list[WorkloadLabelerRow] = []
    for labeler in sorted(per_labeler, key=str.casefold):
        batch_rows: list[WorkloadBatchRow] = []
        totals = {
            "assigned": 0,
            "completed": 0,
            "pending": 0,
            "rework": 0,
            "cancelled": 0,
        }
        for batch in sorted(per_labeler[labeler], key=str.casefold):
            by_status = per_labeler[labeler][batch]
            assigned = sum(by_status.values())
            completed = by_status.get("submitted", 0)
            batch_rows.append(
                {
                    "batch": batch,
                    "assigned": assigned,
                    "completed": completed,
                    "pending": by_status.get("pending", 0),
                    "rework": by_status.get("rework", 0),
                    "cancelled": by_status.get("cancelled", 0),
                    "completion_percent": _percent(completed, assigned),
                }
            )
            totals["assigned"] += assigned
            totals["completed"] += completed
            totals["pending"] += by_status.get("pending", 0)
            totals["rework"] += by_status.get("rework", 0)
            totals["cancelled"] += by_status.get("cancelled", 0)
        rows.append(
            {
                "labeler": labeler,
                "assigned": totals["assigned"],
                "completed": totals["completed"],
                "pending": totals["pending"],
                "rework": totals["rework"],
                "cancelled": totals["cancelled"],
                "completion_percent": _percent(totals["completed"], totals["assigned"]),
                "batches": batch_rows,
            }
        )
    assigned = sum(r["assigned"] for r in rows)
    completed = sum(r["completed"] for r in rows)
    median_percent, median_labelers = _median_percent(rows)
    return {
        "start": start,
        "end": end,
        "assigned": assigned,
        "completed": completed,
        "completion_percent": _percent(completed, assigned),
        "median_labeler_completion_percent": median_percent,
        "median_labeler_completion_labelers": median_labelers,
        "rows": rows,
    }


def _percent_text(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def workload_csv(report: WorkloadReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "from",
            "to",
            "labeler",
            "batch",
            "assigned",
            "completed",
            "pending",
            "rework",
            "cancelled",
            "completion_percent",
            "overall_completion_percent",
            "median_labeler_completion_percent",
            "median_labeler_completion_labelers",
        ]
    )
    summary = [
        _percent_text(report["completion_percent"]),
        _percent_text(report["median_labeler_completion_percent"]),
        report["median_labeler_completion_labelers"],
    ]
    for row in report["rows"]:
        writer.writerow(
            [
                report["start"],
                report["end"],
                _csv_cell(row["labeler"]),
                "all batches",
                row["assigned"],
                row["completed"],
                row["pending"],
                row["rework"],
                row["cancelled"],
                _percent_text(row["completion_percent"]),
                *summary,
            ]
        )
        for batch in row["batches"]:
            writer.writerow(
                [
                    report["start"],
                    report["end"],
                    _csv_cell(row["labeler"]),
                    _csv_cell(batch["batch"]),
                    batch["assigned"],
                    batch["completed"],
                    batch["pending"],
                    batch["rework"],
                    batch["cancelled"],
                    _percent_text(batch["completion_percent"]),
                    *summary,
                ]
            )
    return out.getvalue()
