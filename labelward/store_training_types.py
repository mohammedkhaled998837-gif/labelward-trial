"""Row shapes for store_training_sessions.

The TypedDicts name every stored column the training methods return,
checked against store_core_schema (recorded_date arrives by migration
in store.py); the builders read sqlite rows field by field and narrow
the stored label-set JSON instead of assuming its shape. Behavior
unchanged.
"""

import json
import sqlite3
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import TypedDict

from .store_common import StoreError


class TrainingExerciseRow(TypedDict):
    """One training_exercises row joined to its item and batch, with
    label_set_json read back as label_set and the before/after match
    judged against the expected label."""

    id: int
    session_id: int
    item_id: int
    batch_id: int
    external_id: str
    before_label: str | None
    expected_label: str
    answer_label: str | None
    answered_at: str | None
    text: str | None
    image: str | None
    batch_name: str
    label_set: list[str]
    before_correct: bool
    answer_correct: bool | None


class TrainingSessionSummaryRow(TypedDict):
    """One training session without its exercises: the session row
    and the measured before/after counts; the bar is judged only
    on a completed set, so a partial denominator reads as neither
    met nor missed."""

    id: int
    labeler_id: int
    labeler_name: str
    name: str
    bar_name: str
    bar_percent: float
    status: str
    created_by: str
    created_at: str
    attended_at: str | None
    attended_recorded_by: str | None
    completed_at: str | None
    completed_by: str | None
    cancelled_at: str | None
    cancelled_by: str | None
    cancel_reason: str | None
    recorded_date: str | None
    total: int
    before_compared: int
    before_matched: int
    after_answered: int
    after_matched: int
    before_percent: float | None
    after_percent: float | None
    bar_met: bool | None


class TrainingSessionRow(TrainingSessionSummaryRow):
    """One training_sessions row with its exercises."""

    exercises: list[TrainingExerciseRow]


def median_improvement_points(
    sessions: Sequence[TrainingSessionSummaryRow],
) -> Fraction | None:
    """Median after-minus-before improvement, in percentage points,
    over completed sessions only: the middle value after sorting,
    or the mean of the two middle values for an even count
    (NIST/SEMATECH e-Handbook 1.3.5.1). Open and cancelled sessions
    stay outside, and no completed session is undefined, never
    zero. No improvement target is set."""
    improvements = sorted(
        Fraction(100 * s["after_matched"], s["after_answered"])
        - Fraction(100 * s["before_matched"], s["before_compared"])
        for s in sessions
        if s["status"] == "completed" and s["after_answered"] and s["before_compared"]
    )
    if not improvements:
        return None
    middle = len(improvements) // 2
    if len(improvements) % 2:
        return improvements[middle]
    return (improvements[middle - 1] + improvements[middle]) / 2


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def label_set(text: str) -> list[str]:
    """The stored label set as written; a malformed shape is refused
    by name instead of crashing or matching by accident."""
    try:
        loaded: object = json.loads(text)
    except ValueError:
        raise StoreError(
            "the stored label set is not readable; nothing was changed"
        ) from None
    if not isinstance(loaded, list) or not all(
        isinstance(entry, str) for entry in loaded
    ):
        raise StoreError(
            "the stored label set is not a list of labels; nothing was changed"
        )
    return [str(entry) for entry in loaded]


def exercise_row(row: sqlite3.Row) -> TrainingExerciseRow:
    before_label = _opt_str(row["before_label"])
    expected_label = str(row["expected_label"])
    answer_label = _opt_str(row["answer_label"])
    return {
        "id": int(row["id"]),
        "session_id": int(row["session_id"]),
        "item_id": int(row["item_id"]),
        "batch_id": int(row["batch_id"]),
        "external_id": str(row["external_id"]),
        "before_label": before_label,
        "expected_label": expected_label,
        "answer_label": answer_label,
        "answered_at": _opt_str(row["answered_at"]),
        "text": _opt_str(row["text"]),
        "image": _opt_str(row["image"]),
        "batch_name": str(row["batch_name"]),
        "label_set": label_set(str(row["label_set_json"])),
        "before_correct": before_label == expected_label,
        "answer_correct": (
            None if answer_label is None else answer_label == expected_label
        ),
    }


def session_row(
    row: sqlite3.Row, exercises: list[TrainingExerciseRow]
) -> TrainingSessionRow:
    bar_percent = float(row["bar_percent"])
    total = len(exercises)
    before_matched = sum(1 for e in exercises if e["before_correct"])
    answered = [e for e in exercises if e["answer_label"] is not None]
    after_answered = len(answered)
    after_matched = sum(1 for e in answered if e["answer_correct"])
    after_percent = 100.0 * after_matched / after_answered if after_answered else None
    return {
        "id": int(row["id"]),
        "labeler_id": int(row["labeler_id"]),
        "labeler_name": str(row["labeler_name"]),
        "name": str(row["name"]),
        "bar_name": str(row["bar_name"]),
        "bar_percent": bar_percent,
        "status": str(row["status"]),
        "created_by": str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "attended_at": _opt_str(row["attended_at"]),
        "attended_recorded_by": _opt_str(row["attended_recorded_by"]),
        "completed_at": _opt_str(row["completed_at"]),
        "completed_by": _opt_str(row["completed_by"]),
        "cancelled_at": _opt_str(row["cancelled_at"]),
        "cancelled_by": _opt_str(row["cancelled_by"]),
        "cancel_reason": _opt_str(row["cancel_reason"]),
        "recorded_date": _opt_str(row["recorded_date"]),
        "exercises": exercises,
        "total": total,
        "before_compared": total,
        "before_matched": before_matched,
        "after_answered": after_answered,
        "after_matched": after_matched,
        "before_percent": (100.0 * before_matched / total if total else None),
        "after_percent": after_percent,
        # The bar is judged only on a completed set: a partial
        # denominator must not read as met or missed. The verdict
        # itself is exact: 2 of 3 is 200/3 percent, below a bar
        # typed 66.66666666666667, although float rounds both
        # sides to the same number and would call it met.
        "bar_met": (
            None
            if after_answered < total or not total or after_percent is None
            else Fraction(100 * after_matched, after_answered)
            >= Fraction(Decimal(str(bar_percent)))
        ),
    }
