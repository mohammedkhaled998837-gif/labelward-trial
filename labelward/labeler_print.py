"""Printable labeler report: one labeler's standing and workload.

The print screen and this export read the same labeler record and
assignment queue the labeler screen already shows, so the paper
copy can never disagree with the screen. Counts are assignments
by their current status, overall and per batch; the submitted
share is submitted / assigned and stays undefined (blank here)
when nothing is assigned, never 0. The median assignments per
batch is the middle per-batch assignment count (the mean of the
two middle counts for an even number of batches), after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location; every batch with at least one assignment
for this labeler counts once, and with no assignments the median
is undefined, never 0. The program sets no grade, pass bar,
ranking, or typical batch size from these numbers.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

if TYPE_CHECKING:
    from .store_batches_assign import LabelerQueueRow
    from .store_batches_labelers import LabelerRow


class LabelerBatchRow(TypedDict):
    """One batch line of the labeler report."""

    batch_id: int
    batch_name: str
    assigned: int
    submitted: int
    pending: int
    rework: int
    other: int
    share: float | None


class LabelerReport(TypedDict):
    """The whole printable labeler report."""

    assigned: int
    submitted: int
    pending: int
    rework: int
    other: int
    open: int
    share: float | None
    median_assignments_per_batch: float | None
    batches: list[LabelerBatchRow]


def _counts(rows: list[LabelerQueueRow]) -> tuple[int, int, int, int]:
    submitted = sum(1 for row in rows if row["status"] == "submitted")
    pending = sum(1 for row in rows if row["status"] == "pending")
    rework = sum(1 for row in rows if row["status"] == "rework")
    return submitted, pending, rework, len(rows) - submitted - pending - rework


def _median_count(counts: list[int]) -> float | None:
    if not counts:
        return None
    ordered = sorted(counts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def median_assignments_per_batch_text(value: float | None) -> str:
    """The median as the queue screen and printable report show it."""
    return "undefined" if value is None else f"{value:.2f}"


def labeler_report(queue: list[LabelerQueueRow]) -> LabelerReport:
    submitted, pending, rework, other = _counts(queue)
    by_batch: dict[int, list[LabelerQueueRow]] = {}
    for row in queue:
        by_batch.setdefault(row["batch_id"], []).append(row)
    batches: list[LabelerBatchRow] = []
    for batch_id in sorted(by_batch, key=lambda bid: by_batch[bid][0]["batch_name"]):
        rows = by_batch[batch_id]
        b_sub, b_pen, b_rew, b_other = _counts(rows)
        batches.append(
            {
                "batch_id": batch_id,
                "batch_name": rows[0]["batch_name"],
                "assigned": len(rows),
                "submitted": b_sub,
                "pending": b_pen,
                "rework": b_rew,
                "other": b_other,
                "share": b_sub / len(rows) if rows else None,
            }
        )
    return {
        "assigned": len(queue),
        "submitted": submitted,
        "pending": pending,
        "rework": rework,
        "other": other,
        "open": pending + rework,
        "share": submitted / len(queue) if queue else None,
        "median_assignments_per_batch": _median_count(
            [batch["assigned"] for batch in batches]
        ),
        "batches": batches,
    }


def _percent(share: float | None) -> str:
    return f"{share * 100:.1f}" if share is not None else ""


def labeler_print_csv(labeler: LabelerRow, report: LabelerReport) -> bytes:
    median = report["median_assignments_per_batch"]
    median_text = "" if median is None else f"{median:.2f}"
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "section",
            "labeler",
            "batch",
            "assigned",
            "submitted",
            "pending",
            "rework",
            "other",
            "submitted_share_percent",
            "median_assignments_per_batch",
        ]
    )
    writer.writerow(
        [
            "summary",
            _csv_cell(labeler["name"]),
            "",
            report["assigned"],
            report["submitted"],
            report["pending"],
            report["rework"],
            report["other"],
            _percent(report["share"]),
            median_text,
        ]
    )
    for batch in report["batches"]:
        writer.writerow(
            [
                "batch",
                _csv_cell(labeler["name"]),
                _csv_cell(batch["batch_name"]),
                batch["assigned"],
                batch["submitted"],
                batch["pending"],
                batch["rework"],
                batch["other"],
                _percent(batch["share"]),
                median_text,
            ]
        )
    return out.getvalue().encode("utf-8")
