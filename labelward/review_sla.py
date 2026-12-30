"""Review turnaround against a target the QA lead declares.

The leader declares, per batch, how many days a review packet may
take — the target, its basis, who decided it, and the date it takes
effect; nothing is preselected and no target is invented. Each
packet is recorded plainly pending or reviewed with its ready date,
reviewed date, and reviewer. Turnaround is reviewed date minus
ready date in days. The share within target is undefined, never 0,
when no target stands or nothing has been reviewed yet, and pending
and over-target packets are named beside their counts. The median
turnaround of standing reviewed packets stands beside the average
and longest; it is undefined when nothing has been reviewed.
"""

import datetime
import io
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class TargetRow(TypedDict):
    id: int
    target_days: int
    basis: str
    decided_by: str
    effective_date: str
    withdrawn: bool


class EntryRow(TypedDict):
    id: int
    reference: str
    ready_date: str
    state: str
    reviewed_date: str | None
    reviewer: str
    note: str | None
    withdrawn: bool
    turnaround_days: int | None
    verdict: str
    judged_target_days: int | None
    judged_target_basis: str | None
    judged_target_decided_by: str | None
    judged_target_effective_date: str | None


class ReviewSlaReport(TypedDict):
    targets: list[TargetRow]
    entries: list[EntryRow]
    target_days: int | None
    target_basis: str | None
    target_decided_by: str | None
    target_effective_date: str | None
    current_target_id: int | None
    standing_entries: int
    withdrawn_entries: int
    reviewed: int
    pending: int
    pending_references: list[str]
    within: int
    over: int
    over_references: list[str]
    percent_within: Decimal | None
    average_days: Decimal | None
    median_days: Decimal | None
    longest_days: int | None


def _turnaround(entry: EntryRow) -> int | None:
    if entry["state"] != "reviewed" or entry["reviewed_date"] is None:
        return None
    ready = datetime.date.fromisoformat(entry["ready_date"])
    reviewed = datetime.date.fromisoformat(entry["reviewed_date"])
    return (reviewed - ready).days


def review_sla_report(
    targets: list[TargetRow], entries: list[EntryRow]
) -> ReviewSlaReport:
    current: TargetRow | None = None
    for target in targets:
        if target["withdrawn"]:
            continue
        if current is None or (target["effective_date"], target["id"]) >= (
            current["effective_date"],
            current["id"],
        ):
            current = target
    target_days = current["target_days"] if current else None
    standing = [e for e in entries if not e["withdrawn"]]
    for entry in entries:
        entry["turnaround_days"] = _turnaround(entry)
        # A packet is judged by the target in effect on its ready
        # date: declaring a tighter target from next month must
        # not re-judge this month's packets at month closing.
        judged: TargetRow | None = None
        for target in targets:
            if target["withdrawn"] or target["effective_date"] > entry["ready_date"]:
                continue
            if judged is None or (target["effective_date"], target["id"]) >= (
                judged["effective_date"],
                judged["id"],
            ):
                judged = target
        entry["judged_target_days"] = judged["target_days"] if judged else None
        entry["judged_target_basis"] = judged["basis"] if judged else None
        entry["judged_target_decided_by"] = judged["decided_by"] if judged else None
        entry["judged_target_effective_date"] = (
            judged["effective_date"] if judged else None
        )
        if entry["state"] != "reviewed":
            entry["verdict"] = "pending"
        elif judged is None:
            entry["verdict"] = "no target recorded"
        elif (entry["turnaround_days"] or 0) <= judged["target_days"]:
            entry["verdict"] = "within target"
        else:
            entry["verdict"] = "over target"
    reviewed = [e for e in standing if e["state"] == "reviewed"]
    pending = [e for e in standing if e["state"] != "reviewed"]
    days = [e["turnaround_days"] or 0 for e in reviewed]
    within = sum(1 for e in reviewed if e["verdict"] == "within target")
    over_entries = [e for e in reviewed if e["verdict"] == "over target"]
    percent = None
    if reviewed and all(e["judged_target_days"] is not None for e in reviewed):
        percent = (Decimal(within) * 100 / Decimal(len(reviewed))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    average = None
    median = None
    if days:
        average = (Decimal(sum(days)) / Decimal(len(days))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        ordered = sorted(days)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            median_value = Decimal(ordered[middle])
        else:
            median_value = (
                Decimal(ordered[middle - 1]) + Decimal(ordered[middle])
            ) / Decimal(2)
        median = median_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "targets": targets,
        "entries": entries,
        "target_days": target_days,
        "target_basis": current["basis"] if current else None,
        "target_decided_by": current["decided_by"] if current else None,
        "target_effective_date": current["effective_date"] if current else None,
        "current_target_id": current["id"] if current else None,
        "standing_entries": len(standing),
        "withdrawn_entries": len(entries) - len(standing),
        "reviewed": len(reviewed),
        "pending": len(pending),
        "pending_references": [e["reference"] for e in pending],
        "within": within,
        "over": len(over_entries),
        "over_references": [e["reference"] for e in over_entries],
        "percent_within": percent,
        "average_days": average,
        "median_days": median,
        "longest_days": max(days) if days else None,
    }


def review_sla_csv(report: ReviewSlaReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "reference",
            "ready_date",
            "state",
            "reviewed_date",
            "reviewer",
            "note",
            "turnaround_days",
            "verdict",
            "withdrawn",
            "target_days",
            "target_basis",
            "target_decided_by",
            "target_effective_date",
            "reviewed",
            "pending",
            "within",
            "over",
            "percent_within",
            "average_days",
            "median_days",
            "longest_days",
        ]
    )
    percent = report["percent_within"]
    average = report["average_days"]
    median = report["median_days"]
    tail = [
        report["reviewed"],
        report["pending"],
        report["within"],
        report["over"],
        "" if percent is None else format(percent, "f"),
        "" if average is None else format(average, "f"),
        "" if median is None else format(median, "f"),
        "" if report["longest_days"] is None else report["longest_days"],
    ]
    if not report["entries"]:
        writer.writerow(
            [
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "" if report["target_days"] is None else report["target_days"],
                _csv_cell(report["target_basis"] or ""),
                _csv_cell(report["target_decided_by"] or ""),
                report["target_effective_date"] or "",
                *tail,
            ]
        )
    for entry in report["entries"]:
        writer.writerow(
            [
                _csv_cell(entry["reference"]),
                entry["ready_date"],
                entry["state"],
                entry["reviewed_date"] or "",
                _csv_cell(entry["reviewer"]),
                _csv_cell(entry["note"] or ""),
                "" if entry["turnaround_days"] is None else entry["turnaround_days"],
                entry["verdict"],
                "yes" if entry["withdrawn"] else "no",
                ""
                if entry["judged_target_days"] is None
                else entry["judged_target_days"],
                _csv_cell(entry["judged_target_basis"] or ""),
                _csv_cell(entry["judged_target_decided_by"] or ""),
                entry["judged_target_effective_date"] or "",
                *tail,
            ]
        )
    return out.getvalue()
