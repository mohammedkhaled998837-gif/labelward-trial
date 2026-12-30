"""Tasks sheet rows: one set of rows for screen, print and CSV.

The Tasks screen, its printable sheet and its CSV download all read
the same quality-report task states, so the paper copy can never
disagree with the screen. An excluded task is named excluded with
who and why; a task with no final keeps the screen's named reason.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_common import _csv_cell
from .store_quality_agreement import ItemStateRow
from .store_work_submit import StoredAnnotation


class TaskPageRow(TypedDict):
    """One task row every rendering shares."""

    task: str
    content: str
    answers: str
    final: str
    provenance_or_why_no_final: str


def _boxes_text(annotations: Sequence[StoredAnnotation]) -> str:
    return "; ".join(
        f"{a['label']} {a['bbox']} {a.get('coord') or ''}" for a in annotations
    )


def task_page_rows(states: list[ItemStateRow]) -> list[TaskPageRow]:
    rows: list[TaskPageRow] = []
    for state in states:
        item, final = state["item"], state["final"]
        answers = ", ".join(
            f"{s['labeler_name']}: {s['label'] or _boxes_text(s['annotations'])}"
            for s in state["all_submissions"]
        )
        final_text = (
            final["label"] or _boxes_text(final["annotations"]) if final else ""
        )
        exclusion = state["exclusion"]
        if exclusion:
            # Exclusion wins over a final reached before it, as in
            # delivery: the task is left out, so the row must not
            # read as deliverable provenance alone.
            provenance = (
                f"excluded: {exclusion['reason']} by {exclusion['excluded_by']}"
            )
        elif final:
            provenance = final["provenance"]
        else:
            provenance = state["no_final_reason"] or ""
        rows.append(
            {
                "task": item["external_id"],
                "content": (item["text"] or item["image"] or "")[:90],
                "answers": answers,
                "final": final_text,
                "provenance_or_why_no_final": provenance,
            }
        )
    return rows


def median_answers_per_task(states: list[ItemStateRow]) -> Fraction | None:
    """Median active answers per listed task.

    The middle active-answer count over every listed task (the
    mean of the two middle counts for an even task count), each
    task weighted equally including one with no active answer,
    after the NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location. Withdrawn answers stay out;
    no listed task leaves the median undefined, never 0, and no
    typical answers-per-task is sourced, so none is applied.
    """
    counts = sorted(len(state["active_submissions"]) for state in states)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_answers_per_task_text(states: list[ItemStateRow]) -> str:
    median = median_answers_per_task(states)
    if median is None:
        return "undefined"
    return exact_decimal_text(median)


def tasks_csv(states: list[ItemStateRow]) -> bytes:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "task",
            "content",
            "answers",
            "final",
            "provenance_or_why_no_final",
            "median_answers_per_task",
        ]
    )
    median_text = median_answers_per_task_text(states)
    # The screen and print rows preview content at 90 characters;
    # the CSV is the data copy, so it carries the full content
    # instead of silently dropping everything past the preview.
    for state, row in zip(states, task_page_rows(states), strict=True):
        item = state["item"]
        writer.writerow(
            [
                _csv_cell(row["task"]),
                _csv_cell(item["text"] or item["image"] or ""),
                _csv_cell(row["answers"]),
                _csv_cell(row["final"]),
                _csv_cell(row["provenance_or_why_no_final"]),
                median_text if median_text != "undefined" else "",
            ]
        )
    return out.getvalue().encode()
