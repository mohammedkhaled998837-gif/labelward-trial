"""Labelers roster rows: one set of rows for screen, print and CSV.

The Labelers screen, its printable roster and its CSV download all
read the same labeler records and queues, so the paper copy can
never disagree with the screen. A labeler recorded as left is named
left with the recorded reason and recorder, exactly as on screen;
open means pending or rework, as on screen.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_batches_assign import LabelerQueueRow
from .store_batches_labelers import LabelerRow
from .store_common import _csv_cell, joined_text


class RosterRow(TypedDict):
    """One roster row every rendering shares."""

    labeler: str
    standing: str
    joined: str
    assignments: int
    open: int


def standing_text(labeler: LabelerRow) -> str:
    """One labeler's standing as every roster rendering names it.

    A labeler recorded as left is named with the recorded
    left_date, never the left_at day the record was written; an
    old record with no left_date says the date was not recorded
    instead of dressing the writing day up as the leaving day.
    """
    if labeler.get("status") == "left":
        return (
            f"left {labeler.get('left_date') or 'date not recorded'}: "
            f"{labeler['left_reason']} "
            f"(recorded by {labeler['left_by']})"
        )
    return "active"


def roster_rows(
    labelers: Sequence[LabelerRow],
    queues: Sequence[Sequence[LabelerQueueRow]],
) -> list[RosterRow]:
    rows: list[RosterRow] = []
    for labeler, queue in zip(labelers, queues, strict=True):
        standing = standing_text(labeler)
        rows.append(
            {
                "labeler": labeler["name"],
                "standing": standing,
                "joined": joined_text(labeler.get("joined_date")),
                "assignments": len(queue),
                "open": sum(1 for a in queue if a["status"] in ("pending", "rework")),
            }
        )
    return rows


def median_assignments_per_active_labeler(
    rows: Sequence[RosterRow],
) -> Decimal | None:
    """Median assignment count over active labelers, each active
    labeler weighted equally including one holding no assignments:
    the middle count, or the mean of the two middle counts for an
    even labeler count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Labelers recorded as
    left stay out; with no active labeler the median is undefined,
    never 0. No typical workload is invented."""
    counts = sorted(row["assignments"] for row in rows if row["standing"] == "active")
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Decimal(counts[middle])
    return Decimal(counts[middle - 1] + counts[middle]) / 2


def median_open_assignments_per_active_labeler(
    rows: Sequence[RosterRow],
) -> Fraction | None:
    """Median open-assignment count over active labelers, each
    active labeler weighted equally including one holding no open
    work: the middle count, or the mean of the two middle counts
    for an even labeler count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). Open
    means pending or rework, as on the roster. Labelers recorded
    as left stay out; with no active labeler the median is
    undefined, never 0. No typical open workload is invented."""
    counts = sorted(row["open"] for row in rows if row["standing"] == "active")
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def roster_csv(rows: Sequence[RosterRow]) -> bytes:
    median = median_assignments_per_active_labeler(rows)
    open_median = median_open_assignments_per_active_labeler(rows)
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "labeler",
            "standing",
            "joined",
            "assignments",
            "open",
            "median_assignments_per_active_labeler",
            "median_open_assignments_per_active_labeler",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                _csv_cell(row["labeler"]),
                _csv_cell(row["standing"]),
                # The cell says the whole sentence the screen and
                # print show, so the CSV alone never reads as a date.
                _csv_cell(
                    "joined date not recorded"
                    if row["joined"] == "date not recorded"
                    else row["joined"]
                ),
                row["assignments"],
                row["open"],
                "" if median is None else exact_decimal_text(median),
                "" if open_median is None else exact_decimal_text(open_median),
            ]
        )
    return out.getvalue().encode()
