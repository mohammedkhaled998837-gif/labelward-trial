"""Prediction uncertainty queue at the lead's threshold.

Model predictions imported with a batch are stored apart from
labeler work: they never enter agreement, finals, or delivery.
Per task the lowest scored prediction decides (the most
uncertain one), with its predicted label and model version. The
queue lists tasks whose confidence is strictly below a threshold
the lead enters; there is no default and no sourced value, so
nothing is listed or exported before the choice. A prediction
with no recorded score is counted as no-score and never queued
on a guessed confidence. Beside the counts stands the median
scored confidence: the middle deciding confidence over scored
tasks (the mean of the two middle values for an even count;
NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1,
Measures of Location), undefined when no task is scored. No
confidence band is sourced, so none is applied.
"""

import io
import re
from decimal import Decimal, InvalidOperation
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell


class UncertaintyRow(TypedDict):
    """One queued task: its least-confident prediction."""

    item_id: int
    external_id: str
    text: str
    predicted_label: str
    model_version: str
    confidence: Decimal


class UncertaintyReport(TypedDict):
    """Threshold, per-task counts, and the queue rows."""

    threshold: Decimal
    tasks: int
    scored: int
    below: int
    at_or_above: int
    no_score: int
    no_prediction: int
    median_confidence: Decimal | None
    rows: list[UncertaintyRow]


class TaskPrediction(TypedDict):
    """A task's deciding prediction, or why it has none."""

    item_id: int
    external_id: str
    text: str
    predicted_label: str
    model_version: str
    confidence: Decimal | None
    has_prediction: bool


def parse_threshold(text: str | None) -> Decimal:
    """The lead's confidence threshold, in (0, 1], no default."""
    if text is None or not text.strip():
        raise StoreError(
            "choose a confidence threshold first; there is no "
            "default and nothing was listed or exported"
        )
    cleaned = text.strip()
    if not re.fullmatch(r"\d+(?:\.\d+)?|\.\d+", cleaned):
        raise StoreError(
            f"confidence threshold {cleaned!r} is not a plain "
            "number above 0 and at most 1; nothing was listed "
            "or exported"
        )
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise StoreError(
            f"confidence threshold {cleaned!r} is not a number; "
            "nothing was listed or exported"
        ) from None
    if value <= 0 or value > 1:
        raise StoreError(
            f"confidence threshold {cleaned!r} is outside (0, 1]; "
            "nothing was listed or exported"
        )
    return value


def uncertainty_report(
    tasks: list[TaskPrediction], threshold: Decimal
) -> UncertaintyReport:
    """Queue tasks strictly below the lead's threshold.

    Sorted by confidence ascending, ties by task id, so the
    least confident work comes first.
    """
    rows: list[UncertaintyRow] = []
    confidences: list[Decimal] = []
    scored = no_score = no_prediction = 0
    for task in tasks:
        confidence = task["confidence"]
        if confidence is None:
            if task["has_prediction"]:
                no_score += 1
            else:
                no_prediction += 1
            continue
        scored += 1
        confidences.append(confidence)
        if confidence < threshold:
            rows.append(
                {
                    "item_id": task["item_id"],
                    "external_id": task["external_id"],
                    "text": task["text"],
                    "predicted_label": task["predicted_label"],
                    "model_version": task["model_version"],
                    "confidence": confidence,
                }
            )
    rows.sort(key=lambda r: (r["confidence"], r["external_id"]))
    confidences.sort()
    median: Decimal | None = None
    if confidences:
        middle = len(confidences) // 2
        if len(confidences) % 2:
            median = confidences[middle]
        else:
            median = (confidences[middle - 1] + confidences[middle]) / 2
    return {
        "threshold": threshold,
        "tasks": len(tasks),
        "scored": scored,
        "below": len(rows),
        "at_or_above": scored - len(rows),
        "no_score": no_score,
        "no_prediction": no_prediction,
        "median_confidence": median,
        "rows": rows,
    }


def exact_threshold_text(threshold: Decimal) -> str:
    """The lead's threshold exactly as typed, at least four places.

    A fixed four-place format rounds a longer typed threshold
    (0.1234567 -> 0.1235), and a link or CSV carrying the rounded
    value queues a different set of tasks than the screen chose.
    """
    exponent = threshold.as_tuple().exponent
    if not isinstance(exponent, int):
        raise StoreError(
            f"confidence threshold {threshold} is not a finite "
            "number; nothing was listed or exported"
        )
    places = max(4, -exponent)
    return f"{threshold:.{places}f}"


def uncertainty_csv(report: UncertaintyReport) -> str:
    """The queue as CSV, threshold on every row."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "external_id",
            "predicted_label",
            "model_version",
            "confidence",
            "threshold",
            "median_confidence",
            "text",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["external_id"]),
                _csv_cell(row["predicted_label"]),
                _csv_cell(row["model_version"]),
                f"{row['confidence']:.4f}",
                exact_threshold_text(report["threshold"]),
                ""
                if report["median_confidence"] is None
                else f"{report['median_confidence']:.4f}",
                _csv_cell(row["text"]),
            ]
        )
    return out.getvalue()
