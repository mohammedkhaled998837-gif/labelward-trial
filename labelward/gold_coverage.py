"""Gold coverage per label: does the known-answer set test each label?

A per-labeler gold score only speaks for the labels the gold set
actually contains. This report reads the same gold rows the score
and the difficulty ranking read, grouped by expected label over
the batch's whole label set, so a label with no active gold task
is named uncovered instead of silently absent. Withdrawn tasks
are counted beside their label and their answers stay out, as in
the score; withdrawing the last gold task of a label uncovers
that label until it is restored. Rows list gaps first, then the
least-covered labels. No minimum gold per label is set by the
program: how much is enough is the lead's call, and a share or
rate with nothing behind it is undefined, never 0.

Beside the covered count stands the median active gold tasks
per label over the whole label set, uncovered labels included
at zero: the middle count, or the mean of the two middle counts
for an even number of labels, after the NIST/SEMATECH
e-Handbook of Statistical Methods, section 1.3.5.1
(https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
It says how much gold a typical label carries; it sets no
minimum, and with no labels at all it is undefined, never 0.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

if TYPE_CHECKING:
    from .store_gold import GoldRow


class GoldCoverageRow(TypedDict):
    label: str
    active_tasks: int
    withdrawn_tasks: int
    assigned: int
    answered: int
    correct: int
    wrong: int
    share: float | None
    rate: float | None
    covered: bool


class GoldCoverageReport(TypedDict):
    rows: list[GoldCoverageRow]
    labels_total: int
    labels_covered: int
    uncovered_labels: list[str]
    coverage_rate: float | None
    median_active_tasks: float | None
    active_tasks: int
    withdrawn_tasks: int
    assigned: int
    answered: int
    correct: int
    overall_rate: float | None


def coverage_report(label_set: list[str], gold: list[GoldRow]) -> GoldCoverageReport:
    rows: list[GoldCoverageRow] = []
    for label in label_set:
        tasks = [task for task in gold if task["expected_label"] == label]
        active = [task for task in tasks if task["status"] == "active"]
        answered = sum(task["answered"] for task in active)
        correct = sum(task["correct"] for task in active)
        rows.append(
            {
                "label": label,
                "active_tasks": len(active),
                "withdrawn_tasks": len(tasks) - len(active),
                "assigned": sum(task["assigned"] for task in active),
                "answered": answered,
                "correct": correct,
                "wrong": answered - correct,
                "share": None,
                "rate": (correct / answered) if answered else None,
                "covered": bool(active),
            }
        )
    active_total = sum(row["active_tasks"] for row in rows)
    for row in rows:
        row["share"] = row["active_tasks"] / active_total if active_total else None
    order = {label: index for index, label in enumerate(label_set)}
    rows.sort(key=lambda row: (row["active_tasks"], order[row["label"]]))
    answered_total = sum(row["answered"] for row in rows)
    correct_total = sum(row["correct"] for row in rows)
    covered = sum(1 for row in rows if row["covered"])
    counts = sorted(row["active_tasks"] for row in rows)
    if counts:
        middle = len(counts) // 2
        median_active = (
            float(counts[middle])
            if len(counts) % 2
            else (counts[middle - 1] + counts[middle]) / 2
        )
    else:
        median_active = None
    return {
        "rows": rows,
        "labels_total": len(label_set),
        "labels_covered": covered,
        "uncovered_labels": [
            label
            for label in label_set
            if not any(row["label"] == label and row["covered"] for row in rows)
        ],
        "coverage_rate": (covered / len(label_set) if label_set else None),
        "median_active_tasks": median_active,
        "active_tasks": active_total,
        "withdrawn_tasks": sum(row["withdrawn_tasks"] for row in rows),
        "assigned": sum(row["assigned"] for row in rows),
        "answered": answered_total,
        "correct": correct_total,
        "overall_rate": (correct_total / answered_total if answered_total else None),
    }


def coverage_csv(batch_name: str, report: GoldCoverageReport) -> bytes:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "batch",
            "label",
            "covered",
            "active_gold_tasks",
            "withdrawn_gold_tasks",
            "share_percent",
            "assigned",
            "answered",
            "correct",
            "wrong",
            "correct_rate_percent",
            "median_active_tasks_per_label",
        ]
    )
    median = report["median_active_tasks"]
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(batch_name),
                _csv_cell(row["label"]),
                "yes" if row["covered"] else "no",
                row["active_tasks"],
                row["withdrawn_tasks"],
                f"{row['share'] * 100:.1f}" if row["share"] is not None else "",
                row["assigned"],
                row["answered"],
                row["correct"],
                row["wrong"],
                f"{row['rate'] * 100:.1f}" if row["rate"] is not None else "",
                f"{median:.2f}" if median is not None else "",
            ]
        )
    return out.getvalue().encode("utf-8")
