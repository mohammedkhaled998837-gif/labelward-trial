"""Guideline version per batch and who acknowledged it.

The leader records which guideline version a batch is on — the
version label, the date it takes effect, and what changed — and
each assigned labeler's acknowledgement, plainly pending or
acknowledged; nothing is preselected and no acknowledgement
deadline is invented. The current version is the standing version
with the latest effective date, and its pending labelers are named:
an explicit pending acknowledgement and no acknowledgement at all
both count as pending. Beside the acknowledged share stands the
median days to acknowledge the current version — acknowledgement
date minus effective date over its standing acknowledged
acknowledgements, the middle value or the mean of the two middle
values (NIST/SEMATECH e-Handbook of Statistical Methods 1.3.5.1);
undefined, never 0, when nobody has acknowledged it yet.
"""

import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell, identity_key


class AckRow(TypedDict):
    id: int
    version_id: int
    labeler_name: str
    state: str
    ack_date: str | None
    note: str | None
    withdrawn: bool


class VersionRow(TypedDict):
    id: int
    version: str
    effective_date: str
    summary: str
    withdrawn: bool
    acks: list[AckRow]


class GuidelineReport(TypedDict):
    versions: list[VersionRow]
    assigned_labelers: list[str]
    assigned: int
    current_version: str | None
    current_version_id: int | None
    acknowledged: int
    pending: int
    pending_labelers: list[str]
    percent_acknowledged: Decimal | None
    median_days_to_acknowledge: Decimal | None
    standing_versions: int
    withdrawn_versions: int


def guideline_report(
    versions: list[VersionRow], assigned_labelers: list[str]
) -> GuidelineReport:
    standing = [v for v in versions if not v["withdrawn"]]
    current: VersionRow | None = None
    for version in standing:
        if current is None or (version["effective_date"], version["id"]) >= (
            current["effective_date"],
            current["id"],
        ):
            current = version
    acknowledged_names: set[str] = set()
    if current is not None:
        acknowledged_names = {
            identity_key(a["labeler_name"])
            for a in current["acks"]
            if not a["withdrawn"] and a["state"] == "acknowledged"
        }
    pending_labelers = [
        name
        for name in assigned_labelers
        if identity_key(name) not in acknowledged_names
    ]
    acknowledged = len(assigned_labelers) - len(pending_labelers)
    median_days = None
    if current is not None:
        effective = date.fromisoformat(current["effective_date"])
        days = sorted(
            (date.fromisoformat(a["ack_date"]) - effective).days
            for a in current["acks"]
            if not a["withdrawn"] and a["state"] == "acknowledged" and a["ack_date"]
        )
        if days:
            middle = len(days) // 2
            if len(days) % 2:
                median_days = Decimal(days[middle])
            else:
                median_days = (Decimal(days[middle - 1]) + Decimal(days[middle])) / 2
            median_days = median_days.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    percent = None
    if current is not None and assigned_labelers:
        percent = (
            Decimal(acknowledged) * 100 / Decimal(len(assigned_labelers))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "versions": versions,
        "assigned_labelers": assigned_labelers,
        "assigned": len(assigned_labelers),
        "current_version": current["version"] if current else None,
        "current_version_id": current["id"] if current else None,
        "acknowledged": acknowledged,
        "pending": len(pending_labelers),
        "pending_labelers": pending_labelers,
        "percent_acknowledged": percent,
        "median_days_to_acknowledge": median_days,
        "standing_versions": len(standing),
        "withdrawn_versions": len(versions) - len(standing),
    }


def guideline_csv(report: GuidelineReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "version",
            "effective_date",
            "summary",
            "version_withdrawn",
            "current",
            "labeler",
            "state",
            "ack_date",
            "note",
            "ack_withdrawn",
            "assigned",
            "acknowledged",
            "pending",
            "percent_acknowledged",
            "median_days_to_acknowledge",
        ]
    )
    percent = report["percent_acknowledged"]
    median_days = report["median_days_to_acknowledge"]
    for version in report["versions"]:
        base = [
            _csv_cell(version["version"]),
            version["effective_date"],
            _csv_cell(version["summary"]),
            "yes" if version["withdrawn"] else "no",
            "yes" if version["id"] == report["current_version_id"] else "no",
        ]
        tail = [
            report["assigned"],
            report["acknowledged"],
            report["pending"],
            "" if percent is None else format(percent, "f"),
            "" if median_days is None else format(median_days, "f"),
        ]
        if not version["acks"]:
            writer.writerow([*base, "", "", "", "", "", *tail])
        for ack in version["acks"]:
            writer.writerow(
                [
                    *base,
                    _csv_cell(ack["labeler_name"]),
                    ack["state"],
                    ack["ack_date"] or "",
                    _csv_cell(ack["note"] or ""),
                    "yes" if ack["withdrawn"] else "no",
                    *tail,
                ]
            )
    return out.getvalue()
