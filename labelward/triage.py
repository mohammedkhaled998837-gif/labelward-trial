"""Adjudication triage: the current disagreements blocking delivery,
in an order the QA lead chooses.

There is no default priority and no sourced ranking: oldest, label
pair, and labeler pair are the lead's three choices, and nothing is
ordered or exported until one is chosen. Ties break by external task
id, then item id, so the same choice always gives the same list;
the tie-break is declared on the screen, not a hidden priority.
"""

import io
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell
from .store_quality_agreement import ItemStateRow, SubmissionRow
from .store_quality_types import QualityReportRow
from .store_work_submit import StoredAnnotation

TriageCriterion = Literal["oldest", "label", "pair"]
CRITERIA: tuple[TriageCriterion, ...] = ("oldest", "label", "pair")


class TriageRow(TypedDict):
    """One blocking disagreement in the chosen order."""

    rank: int
    item_id: int
    external_id: str
    content: str
    answers: str
    label_pair: str
    labeler_pair: str
    disagreement_since: str


class TriageReport(TypedDict):
    """Blocking count, and the ordered rows once a criterion is chosen."""

    criterion: TriageCriterion | None
    blocking_count: int
    task_count: int
    blocking_percent: Decimal | None
    median_answers: Decimal | None
    rows: list[TriageRow]


def checked_criterion(value: str | None) -> TriageCriterion | None:
    """The lead's chosen criterion, or a named refusal.

    Absence is not an error: the screen shows the blocking count and
    asks. An unknown word is refused by name rather than silently
    replaced with an order nobody chose.
    """
    if value is None or not value.strip():
        return None
    if value == "oldest":
        return "oldest"
    if value == "label":
        return "label"
    if value == "pair":
        return "pair"
    raise StoreError(
        f"unknown triage order {value!r}; choose oldest, label, or "
        "pair; nothing was ordered or exported"
    )


def _answer_text(submission: SubmissionRow) -> str:
    if submission["label"]:
        return submission["label"]
    return (
        "; ".join(_annotation_text(ann) for ann in submission["annotations"])
        or "(no boxes)"
    )


def _annotation_text(annotation: StoredAnnotation) -> str:
    bbox = annotation.get("bbox")
    return f"{annotation['label']} {bbox}" if bbox else annotation["label"]


def _labels_of(state: ItemStateRow) -> tuple[str, ...]:
    labels: set[str] = set()
    for submission in state["active_submissions"]:
        if submission["label"]:
            labels.add(submission["label"])
        for annotation in submission["annotations"]:
            labels.add(annotation["label"])
    return tuple(sorted(labels))


def _blocking_states(quality: QualityReportRow) -> list[ItemStateRow]:
    """Current disagreements with no final and no exclusion.

    The delivery plan blocks exactly these with the reason
    "disagreement not adjudicated"; agreed, adjudicated, single,
    awaiting, rework-open, and excluded tasks never enter the queue.
    """
    return [
        state
        for state in quality["states"]
        if not state["exclusion"]
        and state["final"] is None
        and state["no_final_reason"] == "disagreement not adjudicated"
    ]


def _sort_key(criterion: TriageCriterion, state: ItemStateRow) -> tuple[object, ...]:
    tie = (state["item"]["external_id"], state["item"]["id"])
    if criterion == "oldest":
        since = max(
            (s["submitted_at"] for s in state["active_submissions"]),
            default="",
        )
        return (since, *tie)
    if criterion == "label":
        return (_labels_of(state), *tie)
    names = tuple(sorted(s["labeler_name"] for s in state["active_submissions"]))
    return (names, *tie)


def triage_report(
    quality: QualityReportRow, criterion: TriageCriterion | None
) -> TriageReport:
    """Count the blocking disagreements; order them only if chosen."""
    blocking = _blocking_states(quality)
    task_count = len(quality["states"])
    # The blocking share of every task in the batch, beside the
    # count; undefined when the batch has no tasks, never an
    # invented 0, and no target share is applied.
    blocking_percent = (
        (Decimal(len(blocking)) * 100 / Decimal(task_count)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if task_count
        else None
    )
    # The median active-answer count per blocking task, beside
    # the count and share: the middle value, or the mean of the
    # two middle values for an even count (NIST/SEMATECH
    # e-Handbook 1.3.5.1). Each blocking task weighs equally;
    # agreed, adjudicated, and excluded tasks stay out, and with
    # no blocking task the median is undefined, never zero. No
    # typical answer count is applied.
    answer_counts = sorted(len(state["active_submissions"]) for state in blocking)
    if answer_counts:
        middle = len(answer_counts) // 2
        if len(answer_counts) % 2:
            median_answers = Decimal(answer_counts[middle])
        else:
            median_answers = (
                Decimal(answer_counts[middle - 1] + answer_counts[middle]) / 2
            )
        median_answers = median_answers.quantize(Decimal("0.01"))
    else:
        median_answers = None
    if criterion is None:
        return {
            "criterion": None,
            "blocking_count": len(blocking),
            "task_count": task_count,
            "blocking_percent": blocking_percent,
            "median_answers": median_answers,
            "rows": [],
        }
    ordered = sorted(blocking, key=lambda state: _sort_key(criterion, state))
    rows: list[TriageRow] = []
    for rank, state in enumerate(ordered, start=1):
        item = state["item"]
        rows.append(
            {
                "rank": rank,
                "item_id": item["id"],
                "external_id": item["external_id"],
                "content": item["text"] or item["image"] or "",
                "answers": ", ".join(
                    f"{s['labeler_name']}: {_answer_text(s)}"
                    for s in state["active_submissions"]
                ),
                "label_pair": " vs ".join(_labels_of(state)),
                "labeler_pair": " vs ".join(
                    sorted(s["labeler_name"] for s in state["active_submissions"])
                ),
                "disagreement_since": max(
                    (s["submitted_at"] for s in state["active_submissions"]),
                    default="",
                ),
            }
        )
    return {
        "criterion": criterion,
        "blocking_count": len(blocking),
        "task_count": task_count,
        "blocking_percent": blocking_percent,
        "median_answers": median_answers,
        "rows": rows,
    }


def triage_csv(report: TriageReport) -> str:
    """The ordered queue as CSV, criterion named on every row."""
    criterion = report["criterion"]
    if criterion is None:
        raise StoreError(
            "choose a triage order first (oldest, label, or pair); "
            "there is no default and nothing was exported"
        )
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "rank",
            "external_id",
            "item_id",
            "criterion",
            "blocking_count",
            "task_count",
            "blocking_percent",
            "median_answers",
            "disagreement_since",
            "label_pair",
            "labeler_pair",
            "answers",
            "content",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                row["rank"],
                _csv_cell(row["external_id"]),
                row["item_id"],
                criterion,
                report["blocking_count"],
                report["task_count"],
                ""
                if report["blocking_percent"] is None
                else f"{report['blocking_percent']:.2f}",
                ""
                if report["median_answers"] is None
                else f"{report['median_answers']:.2f}",
                row["disagreement_since"],
                _csv_cell(row["label_pair"]),
                _csv_cell(row["labeler_pair"]),
                _csv_cell(row["answers"]),
                _csv_cell(row["content"]),
            ]
        )
    return out.getvalue()


def criterion_label(criterion: TriageCriterion) -> str:
    """The screen's words for a criterion."""
    labels: dict[TriageCriterion, str] = {
        "oldest": "Oldest disagreement first",
        "label": "By label pair",
        "pair": "By labeler pair",
    }
    return labels[criterion]


def criterion_names() -> Sequence[TriageCriterion]:
    return CRITERIA
