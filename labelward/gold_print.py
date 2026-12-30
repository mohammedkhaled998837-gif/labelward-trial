"""Printable gold report: one combined CSV for the printed page.

The print screen and this export read the same per-labeler
scores, difficulty ranking and coverage report the gold screens
already show, so the paper copy can never disagree with the
screen. Rows carry a section name — summary, labeler, task,
label — so one file holds the whole report. A rate with nothing
behind it stays blank here and undefined on the page, never 0,
and no pass bar or minimum is set by the program.
"""

from __future__ import annotations

import io
from fractions import Fraction
from typing import TYPE_CHECKING

from .csv_writer import csv_writer
from .number_text import exact_decimal_text
from .store_common import _csv_cell

if TYPE_CHECKING:
    from .gold_coverage import GoldCoverageReport
    from .gold_difficulty import GoldDifficultyReport
    from .store_gold import GoldScoreRow


def _percent(rate: float | None) -> str:
    return f"{rate * 100:.1f}" if rate is not None else ""


def median_labeler_score(scores: list[GoldScoreRow]) -> Fraction | None:
    """Median gold score over the labelers who answered, each
    labeler weighted equally: the middle correct / answered
    score, or the mean of the two middle scores for an even
    labeler count, exact as a Fraction (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A labeler who answered nothing has an undefined
    score and stays out; with nobody answered the median is
    undefined, never 0. No pass bar is invented. Distinct from
    the median gold-task correct rate, which weights tasks."""
    values = sorted(
        Fraction(s["correct"], s["answered"]) for s in scores if s["answered"]
    )
    if not values:
        return None
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return (values[middle - 1] + values[middle]) / 2


def median_labeler_score_percent(scores: list[GoldScoreRow]) -> str:
    median = median_labeler_score(scores)
    return "" if median is None else exact_decimal_text(median * 100, 1)


def gold_print_csv(
    batch_name: str,
    scores: list[GoldScoreRow],
    difficulty: GoldDifficultyReport,
    coverage: GoldCoverageReport,
) -> bytes:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "section",
            "batch",
            "name",
            "detail",
            "assigned",
            "answered",
            "correct",
            "wrong",
            "rate_percent",
            "median_labeler_score_percent",
        ]
    )
    median_percent = median_labeler_score_percent(scores)
    uncovered = ", ".join(coverage["uncovered_labels"]) or "none"
    writer.writerow(
        [
            "summary",
            _csv_cell(batch_name),
            _csv_cell(batch_name),
            _csv_cell(
                f"active {coverage['active_tasks']}; "
                f"withdrawn {coverage['withdrawn_tasks']}; "
                f"labels covered {coverage['labels_covered']} of "
                f"{coverage['labels_total']}; uncovered {uncovered}"
            ),
            coverage["assigned"],
            coverage["answered"],
            coverage["correct"],
            coverage["answered"] - coverage["correct"],
            _percent(coverage["overall_rate"]),
            median_percent,
        ]
    )
    for score in scores:
        writer.writerow(
            [
                "labeler",
                _csv_cell(batch_name),
                _csv_cell(score["labeler_name"]),
                "",
                score["assigned"],
                score["answered"],
                score["correct"],
                score["answered"] - score["correct"],
                _percent(score["score"]),
                median_percent,
            ]
        )
    for task in difficulty["rows"]:
        wrong = "; ".join(
            f"{answer['label']}={answer['count']}" for answer in task["wrong_answers"]
        )
        detail = f"expected {task['expected_label']}"
        if wrong:
            detail += f"; wrong {wrong}"
        writer.writerow(
            [
                "task",
                _csv_cell(batch_name),
                _csv_cell(task["external_id"]),
                _csv_cell(detail),
                task["assigned"],
                task["answered"],
                task["correct"],
                task["wrong"],
                _percent(task["rate"]),
                median_percent,
            ]
        )
    for row in coverage["rows"]:
        share = _percent(row["share"])
        writer.writerow(
            [
                "label",
                _csv_cell(batch_name),
                _csv_cell(row["label"]),
                _csv_cell(
                    f"{'covered' if row['covered'] else 'uncovered'}; "
                    f"active {row['active_tasks']}; "
                    f"withdrawn {row['withdrawn_tasks']}; "
                    f"share {share + '%' if share else 'undefined'}"
                ),
                row["assigned"],
                row["answered"],
                row["correct"],
                row["wrong"],
                _percent(row["rate"]),
                median_percent,
            ]
        )
    return out.getvalue().encode("utf-8")
