"""Calibration session consensus and open discussion.

The leader records each task discussed in a named calibration
session with an explicit outcome: consensus, carrying the agreed
label, or discussing, which cannot carry one. Nothing is
preselected and no target share is invented; the consensus share
is undefined when nothing stands. Coverage counts each distinct
task with a standing entry once, however many sessions discussed
it, over every task in the batch; withdrawn entries do not count
and no coverage target is set.
"""

import io
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell


class CalibrationRow(TypedDict):
    id: int
    session_ref: str
    session_date: str
    facilitator: str
    item_id: int
    external_id: str
    outcome: str
    agreed_label: str | None
    note: str
    withdrawn: bool


class CalibrationSessionSummary(TypedDict):
    session_ref: str
    standing: int
    consensus: int
    discussing: int
    percent_consensus: Decimal


class CalibrationReport(TypedDict):
    rows: list[CalibrationRow]
    standing: int
    consensus: int
    discussing: int
    withdrawn: int
    sessions: int
    percent_consensus: Decimal | None
    median_session_percent_consensus: Decimal | None
    median_session_entries: Decimal | None
    q1_session_percent_consensus: Decimal | None
    q3_session_percent_consensus: Decimal | None
    iqr_session_percent_consensus: Decimal | None
    tasks_discussed: int
    batch_tasks: int
    percent_tasks_discussed: Decimal | None
    discussing_items: list[str]
    session_summaries: list[CalibrationSessionSummary]


def _percent(share: Fraction) -> Decimal:
    return (Decimal(share.numerator) * 100 / Decimal(share.denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _quantile(shares: list[Fraction], p: Fraction) -> Fraction:
    position = Fraction(len(shares) - 1) * p
    lower = position.numerator // position.denominator
    if lower + 1 >= len(shares):
        return shares[-1]
    return shares[lower] + (position - lower) * (shares[lower + 1] - shares[lower])


def calibration_report(
    rows: list[CalibrationRow], batch_tasks: int
) -> CalibrationReport:
    standing = [r for r in rows if not r["withdrawn"]]
    consensus = sum(1 for r in standing if r["outcome"] == "consensus")
    discussing = [r for r in standing if r["outcome"] == "discussing"]
    percent = None
    if standing:
        percent = (Decimal(consensus) * 100 / Decimal(len(standing))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    tasks_discussed = len({r["item_id"] for r in standing})
    percent_tasks = None
    if batch_tasks:
        percent_tasks = (
            Decimal(tasks_discussed) * 100 / Decimal(batch_tasks)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    # The same consensus share per session, so a session that never
    # agreed is visible beside the batch share instead of averaged
    # away. Sessions group case-insensitively, as the session count
    # above does, and keep the first standing spelling. A session
    # with standing entries always has a defined share; a session
    # whose entries are all withdrawn has no row.
    grouped: dict[str, list[CalibrationRow]] = {}
    for row in standing:
        grouped.setdefault(row["session_ref"].casefold(), []).append(row)
    session_summaries: list[CalibrationSessionSummary] = []
    for key in sorted(grouped):
        entries = grouped[key]
        agreed = sum(1 for r in entries if r["outcome"] == "consensus")
        session_summaries.append(
            {
                "session_ref": entries[0]["session_ref"],
                "standing": len(entries),
                "consensus": agreed,
                "discussing": len(entries) - agreed,
                "percent_consensus": (
                    Decimal(agreed) * 100 / Decimal(len(entries))
                ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            }
        )
    # The median session share weights every standing session
    # equally, beside the batch share above which weights every
    # entry equally, so one long session cannot hide how the
    # typical session went. Exact fractions of the session counts,
    # undefined when no session stands.
    shares = sorted(Fraction(s["consensus"], s["standing"]) for s in session_summaries)
    # The median session size is the middle standing-entry count
    # across standing sessions (the mean of the two middle counts
    # for an even number of sessions), after the NIST/SEMATECH
    # e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    # Location. Every standing session weighs equally beside the
    # standing total, so one long session cannot stand for the
    # typical session; a session whose entries are all withdrawn
    # is not a standing session and stays out, no standing
    # session means undefined, never 0, and no session size is
    # set as a target.
    sizes = sorted(s["standing"] for s in session_summaries)
    median_entries = None
    if sizes:
        middle = len(sizes) // 2
        median_size = (
            Fraction(sizes[middle])
            if len(sizes) % 2
            else Fraction(sizes[middle - 1] + sizes[middle], 2)
        )
        median_entries = (
            Decimal(median_size.numerator) / Decimal(median_size.denominator)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    median_percent = None
    q1_percent = None
    q3_percent = None
    iqr_percent = None
    if shares:
        middle = len(shares) // 2
        median_share = (
            shares[middle]
            if len(shares) % 2
            else (shares[middle - 1] + shares[middle]) / 2
        )
        median_percent = _percent(median_share)
        # Quartiles of the same session shares, inclusive linear
        # interpolation (Hyndman & Fan 1996, type 7): sorted
        # position 1 + (n - 1) * p for p = 0.25 / 0.75, so the
        # spread of session outcomes stands beside the typical
        # session. One session has Q1 = Q3 = its share and a real
        # IQR of 0; no spread target is invented.
        q1_share = _quantile(shares, Fraction(1, 4))
        q3_share = _quantile(shares, Fraction(3, 4))
        q1_percent = _percent(q1_share)
        q3_percent = _percent(q3_share)
        iqr_percent = _percent(q3_share - q1_share)
    return {
        "rows": rows,
        "standing": len(standing),
        "consensus": consensus,
        "discussing": len(discussing),
        "withdrawn": len(rows) - len(standing),
        "sessions": len({r["session_ref"].casefold() for r in standing}),
        "percent_consensus": percent,
        "median_session_percent_consensus": median_percent,
        "median_session_entries": median_entries,
        "q1_session_percent_consensus": q1_percent,
        "q3_session_percent_consensus": q3_percent,
        "iqr_session_percent_consensus": iqr_percent,
        "tasks_discussed": tasks_discussed,
        "batch_tasks": batch_tasks,
        "percent_tasks_discussed": percent_tasks,
        "discussing_items": sorted(r["external_id"] for r in discussing),
        "session_summaries": session_summaries,
    }


def calibration_csv(report: CalibrationReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "session_ref",
            "session_date",
            "facilitator",
            "external_id",
            "outcome",
            "agreed_label",
            "note",
            "withdrawn",
            "standing",
            "consensus",
            "discussing",
            "percent_consensus",
            "session_standing",
            "session_consensus",
            "session_discussing",
            "session_percent_consensus",
            "median_session_percent_consensus",
            "median_session_entries",
            "q1_session_percent_consensus",
            "q3_session_percent_consensus",
            "iqr_session_percent_consensus",
            "tasks_discussed",
            "batch_tasks",
            "percent_tasks_discussed",
        ]
    )
    percent = report["percent_consensus"]
    percent_tasks = report["percent_tasks_discussed"]
    by_session = {
        summary["session_ref"].casefold(): summary
        for summary in report["session_summaries"]
    }
    for row in report["rows"]:
        summary = by_session.get(row["session_ref"].casefold())
        writer.writerow(
            [
                _csv_cell(row["session_ref"]),
                row["session_date"],
                _csv_cell(row["facilitator"]),
                _csv_cell(row["external_id"]),
                row["outcome"],
                _csv_cell(row["agreed_label"] or ""),
                _csv_cell(row["note"]),
                "yes" if row["withdrawn"] else "no",
                report["standing"],
                report["consensus"],
                report["discussing"],
                "" if percent is None else format(percent, "f"),
                "" if summary is None else summary["standing"],
                "" if summary is None else summary["consensus"],
                "" if summary is None else summary["discussing"],
                "" if summary is None else format(summary["percent_consensus"], "f"),
                ""
                if report["median_session_percent_consensus"] is None
                else format(report["median_session_percent_consensus"], "f"),
                ""
                if report["median_session_entries"] is None
                else format(report["median_session_entries"], "f"),
                ""
                if report["q1_session_percent_consensus"] is None
                else format(report["q1_session_percent_consensus"], "f"),
                ""
                if report["q3_session_percent_consensus"] is None
                else format(report["q3_session_percent_consensus"], "f"),
                ""
                if report["iqr_session_percent_consensus"] is None
                else format(report["iqr_session_percent_consensus"], "f"),
                report["tasks_discussed"],
                report["batch_tasks"],
                "" if percent_tasks is None else format(percent_tasks, "f"),
            ]
        )
    return out.getvalue()
