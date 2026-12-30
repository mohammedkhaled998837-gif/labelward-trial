"""Per-task answer revision timeline for a batch.

One row per task, its whole answer story in recorded-time order:
every answer version (the archived previous answers, then the
standing one), rework sent and resolved, the adjudication, an
accepted single, final corrections, and the exclusion. Each event
names who and when. The first version of an answer is its
original; the standing version is current, or withdrawn when the
labeler withdrew it — originals are never overwritten, so both
stay visible. Gold tasks never enter (the caller passes real
tasks only); excluded tasks stay in with their exclusion named,
because auditing a task needs the whole story. Detection answers
are shown as box counts, since their final is a box set.

The median answer versions per task is the middle per-task
answer-version count, or the mean of the two middle counts for
an even number of tasks (NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location). Every displayed task
counts once, including an excluded task and a task with no
answer yet (a real count of 0); gold tasks never enter. With no
tasks the median is undefined, never 0, and no typical revision
count is applied.

The revised share beside the counts is the revised tasks (a task
where some answer carries more than one version) as a percent of
all displayed tasks, two decimals half-up, from the same counts
printed beside it. With no tasks it is undefined, never 0; no
revised task among tasks is a true 0.00, and no target share is
applied.
"""

import io
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_admin_types import FinalCorrectionRow
from .store_common import _csv_cell
from .store_quality_agreement import ItemStateRow
from .store_quality_types import ReworkRow
from .store_work_submit import StoredAnnotation


class RevisionEvent(TypedDict):
    kind: str
    actor: str
    at: str
    label: str
    standing: str
    detail: str


class RevisionTaskRow(TypedDict):
    external_id: str
    item_id: int
    final_label: str
    final_provenance: str
    revised: bool
    events: list[RevisionEvent]


class RevisionsReport(TypedDict):
    tasks: int
    answer_versions: int
    median_answer_versions: float | None
    revised_tasks: int
    revised_share_percent: Decimal | None
    adjudicated_tasks: int
    accepted_singles: int
    final_corrections: int
    excluded_tasks: int
    events: int
    rows: list[RevisionTaskRow]


def _answer_text(label: str | None, annotations: Sequence[StoredAnnotation]) -> str:
    if label:
        return label
    boxes = [ann for ann in annotations if ann.get("bbox")]
    if boxes:
        names = ", ".join(sorted({ann["label"] for ann in boxes}))
        return f"{len(boxes)} box(es): {names}"
    if annotations:
        return ", ".join(sorted({ann["label"] for ann in annotations}))
    return "(no label)"


def _add(
    timed: list[tuple[str, int, RevisionEvent]], at: str, event: RevisionEvent
) -> None:
    timed.append((at, len(timed), event))


def _median(counts: Sequence[int]) -> float | None:
    if not counts:
        return None
    ordered = sorted(counts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def revised_share_percent(revised: int, tasks: int) -> Decimal | None:
    """Revised tasks as a percent of all displayed tasks, two
    decimals half-up beside the task and revised counts. No tasks
    is undefined, never 0; zero revised among tasks is a true
    0.00. No target share is set."""
    if tasks == 0:
        return None
    return (Decimal(revised) * 100 / Decimal(tasks)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def revisions_report(
    states: Sequence[ItemStateRow],
    rework: Sequence[ReworkRow],
    corrections: Sequence[FinalCorrectionRow],
) -> RevisionsReport:
    rework_by_item: dict[int, list[ReworkRow]] = {}
    for row in rework:
        rework_by_item.setdefault(row["item_id"], []).append(row)
    corrections_by_item: dict[int, list[FinalCorrectionRow]] = {}
    for correction in corrections:
        corrections_by_item.setdefault(correction["item_id"], []).append(correction)

    rows: list[RevisionTaskRow] = []
    answer_versions = 0
    version_counts: list[int] = []
    revised_tasks = 0
    adjudicated_tasks = 0
    accepted_singles = 0
    excluded_tasks = 0
    event_total = 0
    for state in states:
        item = state["item"]
        # (recorded time, insertion order) keeps ties stable: an
        # answer and the adjudication it enabled share a second
        # often enough that the story must not shuffle.
        timed: list[tuple[str, int, RevisionEvent]] = []

        revised = False
        task_versions = 0
        for sub in state["all_submissions"]:
            versions: list[tuple[str, str, str]] = [
                (
                    entry["submitted_at"],
                    _answer_text(entry["label"], entry["annotations"]),
                    entry["note"] or "",
                )
                for entry in sub["history"]
            ]
            versions.append(
                (
                    sub["submitted_at"],
                    _answer_text(sub["label"], sub["annotations"]),
                    "",
                )
            )
            answer_versions += len(versions)
            task_versions += len(versions)
            if len(versions) > 1:
                revised = True
            for index, (at, label, note) in enumerate(versions):
                if index == 0 and len(versions) == 1:
                    standing = (
                        "withdrawn" if sub["status"] == "withdrawn" else "current"
                    )
                elif index == 0:
                    standing = "original"
                elif index == len(versions) - 1:
                    standing = (
                        "withdrawn" if sub["status"] == "withdrawn" else "current"
                    )
                else:
                    standing = "superseded"
                _add(
                    timed,
                    at,
                    {
                        "kind": "answer",
                        "actor": sub["labeler_name"],
                        "at": at,
                        "label": label,
                        "standing": standing,
                        "detail": note,
                    },
                )
        version_counts.append(task_versions)
        for request in rework_by_item.get(item["id"], []):
            _add(
                timed,
                request["created_at"],
                {
                    "kind": "rework_requested",
                    "actor": request["requested_by"],
                    "at": request["created_at"],
                    "label": request["labeler_name"],
                    "standing": request["outcome"],
                    "detail": request["reason"],
                },
            )
            if request["resolved_at"]:
                _add(
                    timed,
                    request["resolved_at"],
                    {
                        "kind": "rework_resolved",
                        "actor": request["labeler_name"],
                        "at": request["resolved_at"],
                        "label": _answer_text(
                            request["rework_answer_label"],
                            request["rework_answer_annotations"] or [],
                        ),
                        "standing": request["outcome"],
                        "detail": "",
                    },
                )
            if request["recalled_at"]:
                _add(
                    timed,
                    request["recalled_at"],
                    {
                        "kind": "rework_recalled",
                        "actor": request["requested_by"],
                        "at": request["recalled_at"],
                        "label": request["labeler_name"],
                        "standing": request["outcome"],
                        "detail": request["reason"],
                    },
                )
        adjudication = state["adjudication"]
        if adjudication:
            adjudicated_tasks += 1
            _add(
                timed,
                adjudication["created_at"],
                {
                    "kind": "adjudication",
                    "actor": adjudication["adjudicator"],
                    "at": adjudication["created_at"],
                    "label": _answer_text(
                        adjudication["final_label"],
                        adjudication["final_annotations"],
                    ),
                    "standing": "final",
                    "detail": adjudication["reason"],
                },
            )
            if adjudication["updated_at"] != adjudication["created_at"]:
                _add(
                    timed,
                    adjudication["updated_at"],
                    {
                        "kind": "adjudication_changed",
                        "actor": adjudication["adjudicator"],
                        "at": adjudication["updated_at"],
                        "label": _answer_text(
                            adjudication["final_label"],
                            adjudication["final_annotations"],
                        ),
                        "standing": "final",
                        "detail": adjudication["reason"],
                    },
                )
        accepted = state["accepted_single"]
        if accepted:
            accepted_singles += 1
            _add(
                timed,
                accepted["created_at"],
                {
                    "kind": "accepted_single",
                    "actor": accepted["accepted_by"],
                    "at": accepted["created_at"],
                    "label": "",
                    "standing": "final",
                    "detail": accepted["reason"],
                },
            )
        for correction in corrections_by_item.get(item["id"], []):
            _add(
                timed,
                correction["created_at"],
                {
                    "kind": "final_correction",
                    "actor": correction["corrected_by"],
                    "at": correction["created_at"],
                    "label": _answer_text(
                        correction["new_label"], correction["new_annotations"]
                    ),
                    "standing": correction["status"],
                    "detail": correction["reason"],
                },
            )
            if correction["withdrawn_at"]:
                _add(
                    timed,
                    correction["withdrawn_at"],
                    {
                        "kind": "final_correction_withdrawn",
                        "actor": correction["withdrawn_by"] or "",
                        "at": correction["withdrawn_at"],
                        "label": _answer_text(
                            correction["previous_label"],
                            correction["previous_annotations"],
                        ),
                        "standing": "withdrawn",
                        "detail": correction["withdraw_reason"] or "",
                    },
                )
        exclusion = state["exclusion"]
        if exclusion:
            excluded_tasks += 1
            _add(
                timed,
                exclusion["created_at"],
                {
                    "kind": "exclusion",
                    "actor": exclusion["excluded_by"],
                    "at": exclusion["created_at"],
                    "label": "",
                    "standing": "excluded",
                    "detail": exclusion["reason"],
                },
            )
        events = [event for _, _, event in sorted(timed)]
        event_total += len(events)
        if revised:
            revised_tasks += 1
        final = state["final"]
        rows.append(
            {
                "external_id": item["external_id"],
                "item_id": item["id"],
                "final_label": (
                    _answer_text(final["label"], final["annotations"]) if final else ""
                ),
                "final_provenance": final["provenance"] if final else "",
                "revised": revised,
                "events": events,
            }
        )
    return {
        "tasks": len(rows),
        "answer_versions": answer_versions,
        "median_answer_versions": _median(version_counts),
        "revised_tasks": revised_tasks,
        "revised_share_percent": revised_share_percent(revised_tasks, len(rows)),
        "adjudicated_tasks": adjudicated_tasks,
        "accepted_singles": accepted_singles,
        "final_corrections": len(corrections),
        "excluded_tasks": excluded_tasks,
        "events": event_total,
        "rows": rows,
    }


def revisions_csv(report: RevisionsReport) -> str:
    median = report["median_answer_versions"]
    median_text = "" if median is None else f"{median:.2f}"
    share = report["revised_share_percent"]
    share_text = "" if share is None else format(share, ".2f")
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "external_id",
            "seq",
            "at",
            "kind",
            "actor",
            "label",
            "standing",
            "detail",
            "final_label",
            "final_provenance",
            "median_answer_versions",
            "revised_share_percent",
        ]
    )
    for task in report["rows"]:
        for seq, event in enumerate(task["events"], start=1):
            writer.writerow(
                [
                    _csv_cell(task["external_id"]),
                    seq,
                    event["at"],
                    event["kind"],
                    _csv_cell(event["actor"]),
                    _csv_cell(event["label"]),
                    event["standing"],
                    _csv_cell(event["detail"]),
                    _csv_cell(task["final_label"]),
                    task["final_provenance"],
                    median_text,
                    share_text,
                ]
            )
    return out.getvalue()
