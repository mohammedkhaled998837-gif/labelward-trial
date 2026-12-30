"""Rework queue from adjudicated disagreements.

Only a task whose answers disagreed and whose final label was
adjudicated can enter the queue. The leader assigns it to a named
person with the assigned date and what to redo; no deadline is
invented. Each entry is open or done; done carries the date, who
did it, and a note. Beside the done share the report carries the
median days to finish of the standing done entries (done date
minus assigned date), the middle value after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of Location;
undefined when nothing is done, never 0, and no finish-time
target is invented.
"""

from decimal import Decimal
from typing import TypedDict

from .queue_common import (
    QUEUE_CSV_TAIL_HEADER,
    QueueRowBase,
    queue_csv_tail,
    queue_report_counts,
    queue_standing_open,
)
from .store_common import _csv_cell, csv_text


class ReworkCandidate(TypedDict):
    item_id: int
    external_id: str
    final_label: str
    answers: str


class ReworkRow(QueueRowBase):
    id: int
    item_id: int
    external_id: str
    final_label: str
    assignee: str


class ReworkReport(TypedDict):
    candidates: list[ReworkCandidate]
    rows: list[ReworkRow]
    standing: int
    open: int
    done: int
    withdrawn: int
    percent_done: Decimal | None
    median_days_to_finish: Decimal | None
    open_by_assignee: dict[str, int]
    open_items: list[str]


def median_finish_phrase(report: ReworkReport) -> str:
    median = report["median_days_to_finish"]
    if median is None:
        return "median days to finish undefined (nothing done yet)"
    return f"median {format(median, 'f')} days to finish"


def rework_report(
    candidates: list[ReworkCandidate], rows: list[ReworkRow]
) -> ReworkReport:
    standing, open_rows = queue_standing_open(rows)
    by_person: dict[str, int] = {}
    for row in open_rows:
        by_person[row["assignee"]] = by_person.get(row["assignee"], 0) + 1
    return {
        "candidates": candidates,
        "rows": rows,
        **queue_report_counts(rows, standing, open_rows),
        "open_by_assignee": by_person,
        "open_items": sorted(r["external_id"] for r in open_rows),
    }


def rework_csv(report: ReworkReport) -> str:
    return csv_text(
        [
            "external_id",
            "final_label",
            "assignee",
            *QUEUE_CSV_TAIL_HEADER,
            "median_days_to_finish",
        ],
        (
            [
                _csv_cell(row["external_id"]),
                _csv_cell(row["final_label"]),
                _csv_cell(row["assignee"]),
                *queue_csv_tail(
                    row,
                    report["standing"],
                    report["open"],
                    report["done"],
                    report["percent_done"],
                ),
                (
                    ""
                    if report["median_days_to_finish"] is None
                    else format(report["median_days_to_finish"], "f")
                ),
            ]
            for row in report["rows"]
        ),
        lineterminator="\n",
    )
