"""Batch delivery checklist: items the leader declares, done/missing.

No checklist is imposed and no state is preselected: the leader
writes each item, its owner, and its due date, and says plainly
whether it is done or missing. Ready means at least one standing
item exists and every standing item is done. Beside the done
share, the median signed done-versus-due days of standing done
items (done date minus the leader's own due date; negative is
early) follows the median definition in the NIST/SEMATECH
e-Handbook of Statistical Methods 1.3.5.1; it is undefined when
no standing item is done, and no deadline is imposed.
"""

import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class ChecklistRow(TypedDict):
    id: int
    item: str
    owner: str
    due_date: str
    state: str
    done_date: str | None
    done_by: str | None
    withdrawn: bool


class ChecklistReport(TypedDict):
    rows: list[ChecklistRow]
    standing: int
    done: int
    missing: int
    withdrawn: int
    percent_done: Decimal | None
    median_done_vs_due_days: Decimal | None
    ready: bool
    missing_items: list[str]


def checklist_report(rows: list[ChecklistRow]) -> ChecklistReport:
    standing = [r for r in rows if not r["withdrawn"]]
    done = sum(1 for r in standing if r["state"] == "done")
    missing_rows = [r for r in standing if r["state"] == "missing"]
    deltas = sorted(
        (date.fromisoformat(r["done_date"]) - date.fromisoformat(r["due_date"])).days
        for r in standing
        if r["state"] == "done" and r["done_date"]
    )
    median = None
    if deltas:
        mid = len(deltas) // 2
        exact = (
            Fraction(deltas[mid])
            if len(deltas) % 2
            else Fraction(deltas[mid - 1] + deltas[mid], 2)
        )
        median = (Decimal(exact.numerator) / Decimal(exact.denominator)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    percent = None
    if standing:
        percent = (Decimal(done) * 100 / Decimal(len(standing))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    return {
        "rows": rows,
        "standing": len(standing),
        "done": done,
        "missing": len(missing_rows),
        "withdrawn": len(rows) - len(standing),
        "percent_done": percent,
        "median_done_vs_due_days": median,
        "ready": bool(standing) and not missing_rows,
        "missing_items": [r["item"] for r in missing_rows],
    }


def checklist_csv(report: ChecklistReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "item",
            "owner",
            "due_date",
            "state",
            "done_date",
            "done_by",
            "withdrawn",
            "standing",
            "done",
            "missing",
            "percent_done",
            "median_done_vs_due_days",
            "ready",
        ]
    )
    percent = report["percent_done"]
    median = report["median_done_vs_due_days"]
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["item"]),
                _csv_cell(row["owner"]),
                row["due_date"],
                row["state"],
                row["done_date"] or "",
                _csv_cell(row["done_by"] or ""),
                "yes" if row["withdrawn"] else "no",
                report["standing"],
                report["done"],
                report["missing"],
                "" if percent is None else format(percent, "f"),
                "" if median is None else format(median, "f"),
                "yes" if report["ready"] else "no",
            ]
        )
    return out.getvalue()
