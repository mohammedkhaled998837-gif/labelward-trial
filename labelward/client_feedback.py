"""Client feedback on a delivered batch, recorded by the leader.

The leader writes what the client sent back — reference, received
date, summary — and records the severity plainly as minor, major,
or blocking; nothing is preselected and no response deadline is
invented. Each item is open or addressed; addressed carries the
date, who answered, and the response sent. Beside the addressed
share, the median days to address is the middle value (mean of the
two middle values for an even count, NIST/SEMATECH e-Handbook
1.3.5.1) of addressed date minus received date over standing
addressed items; undefined when none is addressed, never 0.
"""

import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

SEVERITIES = ("blocking", "major", "minor")


class FeedbackRow(TypedDict):
    id: int
    reference: str
    received_date: str
    summary: str
    severity: str
    state: str
    addressed_date: str | None
    addressed_by: str | None
    response: str | None
    withdrawn: bool


class FeedbackReport(TypedDict):
    rows: list[FeedbackRow]
    standing: int
    open: int
    addressed: int
    withdrawn: int
    percent_addressed: Decimal | None
    median_days_to_address: Decimal | None
    open_by_severity: dict[str, int]
    open_references: list[str]


def feedback_report(rows: list[FeedbackRow]) -> FeedbackReport:
    standing = [r for r in rows if not r["withdrawn"]]
    open_rows = [r for r in standing if r["state"] == "open"]
    addressed = sum(1 for r in standing if r["state"] == "addressed")
    percent = None
    if standing:
        percent = (Decimal(addressed) * 100 / Decimal(len(standing))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    days = sorted(
        (
            date.fromisoformat(r["addressed_date"])
            - date.fromisoformat(r["received_date"])
        ).days
        for r in standing
        if r["state"] == "addressed" and r["addressed_date"]
    )
    median_days = None
    if days:
        middle = len(days) // 2
        total = (
            Decimal(days[middle])
            if len(days) % 2
            else (Decimal(days[middle - 1]) + Decimal(days[middle])) / 2
        )
        median_days = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "rows": rows,
        "standing": len(standing),
        "open": len(open_rows),
        "addressed": addressed,
        "withdrawn": len(rows) - len(standing),
        "percent_addressed": percent,
        "median_days_to_address": median_days,
        "open_by_severity": {
            severity: sum(1 for r in open_rows if r["severity"] == severity)
            for severity in SEVERITIES
        },
        "open_references": [r["reference"] for r in open_rows],
    }


def feedback_csv(report: FeedbackReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "reference",
            "received_date",
            "summary",
            "severity",
            "state",
            "addressed_date",
            "addressed_by",
            "response",
            "withdrawn",
            "standing",
            "open",
            "addressed",
            "percent_addressed",
            "median_days_to_address",
            "open_blocking",
            "open_major",
            "open_minor",
        ]
    )
    percent = report["percent_addressed"]
    median_days = report["median_days_to_address"]
    by_severity = report["open_by_severity"]
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["reference"]),
                row["received_date"],
                _csv_cell(row["summary"]),
                row["severity"],
                row["state"],
                row["addressed_date"] or "",
                _csv_cell(row["addressed_by"] or ""),
                _csv_cell(row["response"] or ""),
                "yes" if row["withdrawn"] else "no",
                report["standing"],
                report["open"],
                report["addressed"],
                "" if percent is None else format(percent, "f"),
                "" if median_days is None else format(median_days, "f"),
                by_severity["blocking"],
                by_severity["major"],
                by_severity["minor"],
            ]
        )
    return out.getvalue()
