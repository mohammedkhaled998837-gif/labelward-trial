"""Gold item difficulty: which known-answer task labelers miss most.

The rate per active gold task is correct / answered over the same
current answers the per-labeler gold score reads, so the two
screens cannot disagree. A task nobody answered has no rate —
undefined, never 0 — and lists after every answered task.
Withdrawn tasks stay out of the ranking and are counted beside
it. No difficulty band is applied; a low rate may mean a hard
task or a wrong key, and that call is the lead's, with the wrong
answers given beside each task. The median task rate beside the
overall rate weights every answered active task equally, while the
overall rate weights every answer equally, so one heavily answered
task cannot move the median the way it moves the overall rate; with
no answered active task the median is undefined, never 0. The
median answered count per active gold task is the middle answered
count over every active task, unanswered tasks included at a real
0 and withdrawn tasks out (mean of the two middle counts for an
even number of active tasks), after the NIST/SEMATECH e-Handbook
of Statistical Methods, section 1.3.5.1, Measures of Location.
With no active gold task it is undefined, never 0, and no typical
answer-count target is applied.
"""

from __future__ import annotations

import io
from fractions import Fraction
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

if TYPE_CHECKING:
    from .store_gold import GoldRow


class GoldWrongAnswer(TypedDict):
    label: str
    count: int


class GoldDifficultyRow(TypedDict):
    item_id: int
    external_id: str
    text: str | None
    expected_label: str
    assigned: int
    answered: int
    correct: int
    wrong: int
    rate: float | None
    wrong_answers: list[GoldWrongAnswer]


class GoldDifficultyReport(TypedDict):
    rows: list[GoldDifficultyRow]
    active_tasks: int
    answered_tasks: int
    unanswered_tasks: int
    withdrawn_tasks: int
    assigned: int
    answered: int
    correct: int
    overall_rate: float | None
    median_task_rate: float | None
    median_answered_per_active_task: float | None


def difficulty_report(
    gold: list[GoldRow],
    wrong_by_item: dict[int, list[GoldWrongAnswer]],
) -> GoldDifficultyReport:
    for answers in wrong_by_item.values():
        answers.sort(key=lambda a: (-a["count"], a["label"]))
    rows: list[GoldDifficultyRow] = []
    withdrawn = 0
    for task in gold:
        if task["status"] != "active":
            withdrawn += 1
            continue
        answered = task["answered"]
        rows.append(
            {
                "item_id": task["item_id"],
                "external_id": task["external_id"],
                "text": task["text"],
                "expected_label": task["expected_label"],
                "assigned": task["assigned"],
                "answered": answered,
                "correct": task["correct"],
                "wrong": answered - task["correct"],
                "rate": (task["correct"] / answered) if answered else None,
                "wrong_answers": wrong_by_item.get(task["item_id"], []),
            }
        )
    rows.sort(
        key=lambda row: (
            row["rate"] is None,
            row["rate"] if row["rate"] is not None else 0.0,
            -row["answered"],
            row["external_id"],
        )
    )
    answered_total = sum(row["answered"] for row in rows)
    correct_total = sum(row["correct"] for row in rows)
    task_rates = sorted(
        Fraction(row["correct"], row["answered"]) for row in rows if row["answered"]
    )
    if task_rates:
        middle = len(task_rates) // 2
        median = (
            task_rates[middle]
            if len(task_rates) % 2
            else (task_rates[middle - 1] + task_rates[middle]) / 2
        )
        median_task_rate: float | None = float(median)
    else:
        median_task_rate = None
    answered_counts = sorted(row["answered"] for row in rows)
    if answered_counts:
        count_middle = len(answered_counts) // 2
        median_answered = (
            Fraction(answered_counts[count_middle])
            if len(answered_counts) % 2
            else Fraction(
                answered_counts[count_middle - 1] + answered_counts[count_middle], 2
            )
        )
        median_answered_per_active_task: float | None = float(median_answered)
    else:
        median_answered_per_active_task = None
    return {
        "rows": rows,
        "active_tasks": len(rows),
        "answered_tasks": sum(1 for row in rows if row["answered"]),
        "unanswered_tasks": sum(1 for row in rows if not row["answered"]),
        "withdrawn_tasks": withdrawn,
        "assigned": sum(row["assigned"] for row in rows),
        "answered": answered_total,
        "correct": correct_total,
        "overall_rate": (correct_total / answered_total if answered_total else None),
        "median_task_rate": median_task_rate,
        "median_answered_per_active_task": median_answered_per_active_task,
    }


def difficulty_csv(batch_name: str, report: GoldDifficultyReport) -> bytes:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "batch",
            "task",
            "expected_label",
            "assigned",
            "answered",
            "correct",
            "wrong",
            "correct_rate_percent",
            "median_task_correct_rate_percent",
            "median_answered_per_active_gold_task",
            "wrong_answers",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(batch_name),
                _csv_cell(row["external_id"]),
                _csv_cell(row["expected_label"]),
                row["assigned"],
                row["answered"],
                row["correct"],
                row["wrong"],
                f"{row['rate'] * 100:.1f}" if row["rate"] is not None else "",
                (
                    f"{report['median_task_rate'] * 100:.1f}"
                    if report["median_task_rate"] is not None
                    else ""
                ),
                (
                    f"{report['median_answered_per_active_task']:.2f}"
                    if report["median_answered_per_active_task"] is not None
                    else ""
                ),
                _csv_cell(
                    "; ".join(
                        f"{a['label']}={a['count']}" for a in row["wrong_answers"]
                    )
                ),
            ]
        )
    return out.getvalue().encode("utf-8")
