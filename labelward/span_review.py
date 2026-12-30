"""Span review queue from differing span sets.

Only a task where at least two labelers' span sets differ can enter
the queue. A span set is the multiset of (label, start, end) spans
one labeler marked; identical sets need no review, and a task with
fewer than two span answers has nothing to compare. The leader
assigns a differing task to a named reviewer with the assigned date
and what to check; no deadline is invented. Each entry is open or
done; done carries the date, who did it, and a note. Beside the
done share the report carries the median days to finish of the
standing done entries (done date minus assigned date), the middle
value after the NIST/SEMATECH e-Handbook of Statistical Methods,
1.3.5.1 Measures of Location; undefined when nothing is done,
never 0, and no finish-time target is invented.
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


class SpanReviewCandidate(TypedDict):
    item_id: int
    external_id: str
    answers: str


class SpanReviewRow(QueueRowBase):
    id: int
    item_id: int
    external_id: str
    answers: str
    reviewer: str


class SpanReviewSummary(TypedDict):
    candidates: list[SpanReviewCandidate]
    rows: list[SpanReviewRow]
    standing: int
    open: int
    done: int
    withdrawn: int
    percent_done: Decimal | None
    median_days_to_finish: Decimal | None
    open_by_reviewer: dict[str, int]
    open_items: list[str]


def median_finish_phrase(report: SpanReviewSummary) -> str:
    median = report["median_days_to_finish"]
    if median is None:
        return "median days to finish undefined (nothing done yet)"
    return f"median {format(median, 'f')} days to finish"


def span_review_summary(
    candidates: list[SpanReviewCandidate], rows: list[SpanReviewRow]
) -> SpanReviewSummary:
    standing, open_rows = queue_standing_open(rows)
    by_person: dict[str, int] = {}
    for row in open_rows:
        by_person[row["reviewer"]] = by_person.get(row["reviewer"], 0) + 1
    return {
        "candidates": candidates,
        "rows": rows,
        **queue_report_counts(rows, standing, open_rows),
        "open_by_reviewer": by_person,
        "open_items": sorted(r["external_id"] for r in open_rows),
    }


def span_review_csv(report: SpanReviewSummary) -> str:
    return csv_text(
        [
            "external_id",
            "answers",
            "reviewer",
            *QUEUE_CSV_TAIL_HEADER,
            "median_days_to_finish",
        ],
        (
            [
                _csv_cell(row["external_id"]),
                _csv_cell(row["answers"]),
                _csv_cell(row["reviewer"]),
                *queue_csv_tail(
                    row,
                    report["standing"],
                    report["open"],
                    report["done"],
                    report["percent_done"],
                ),
                ""
                if report["median_days_to_finish"] is None
                else format(report["median_days_to_finish"], "f"),
            ]
            for row in report["rows"]
        ),
        lineterminator="\n",
    )
