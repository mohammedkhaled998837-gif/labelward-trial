"""Batch quality gate: leader threshold, pass/fail from batch data.

The leader chooses the basis and the threshold percent; nothing is
preselected and no threshold is invented. Agreement is agreed over
compared double-labeled tasks; completion is final-or-excluded over
non-gold tasks. At the threshold passes. The margin is the
observed percent minus the leader's threshold, in percentage
points; it is undefined when the observed percent is undefined.
A zero denominator is undefined, never 0 and never a pass. Beside
the pass/fail counts, the median margin is the middle signed
value (mean of the two middle values for an even count,
NIST/SEMATECH e-Handbook 1.3.5.1) of observed minus threshold,
in percentage points, over standing gates with a defined
observed percent; withdrawn and undefined gates stay out, and
with none defined it is undefined, never 0. This is a batch
verdict for delivery, distinct from the per-labeler quality bar
that sends individual work back.
"""

import io
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell

BASES = ("agreement", "completion")


class GateRow(TypedDict):
    id: int
    basis: str
    threshold_percent: Decimal
    set_by: str
    numerator: int
    denominator: int
    observed_percent: Decimal | None
    margin_points: Decimal | None
    verdict: str
    withdrawn: bool


class GateReport(TypedDict):
    rows: list[GateRow]
    standing: int
    passed: int
    failed: int
    undefined: int
    withdrawn: int
    median_margin_points: Decimal | None


def gate_verdict(
    numerator: int, denominator: int, threshold: Decimal
) -> tuple[Decimal | None, str]:
    if denominator == 0:
        return None, "undefined"
    observed = (Decimal(numerator) * 100 / Decimal(denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    # The verdict compares the exact percent: 2/3 prints 66.67 but
    # is below a 66.67 threshold and must fail, not pass on rounding.
    exact = Fraction(numerator * 100, denominator)
    return observed, "pass" if exact >= Fraction(threshold) else "fail"


def gate_margin(observed: Decimal | None, threshold: Decimal) -> Decimal | None:
    """Observed percent minus threshold, in percentage points."""
    if observed is None:
        return None
    return observed - threshold


def gate_report(rows: list[GateRow]) -> GateReport:
    standing = [r for r in rows if not r["withdrawn"]]
    margins = sorted(
        r["observed_percent"] - r["threshold_percent"]
        for r in standing
        if r["observed_percent"] is not None
    )
    median_margin = None
    if margins:
        middle = len(margins) // 2
        total = (
            margins[middle]
            if len(margins) % 2
            else (margins[middle - 1] + margins[middle]) / 2
        )
        median_margin = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "rows": rows,
        "standing": len(standing),
        "passed": sum(1 for r in standing if r["verdict"] == "pass"),
        "failed": sum(1 for r in standing if r["verdict"] == "fail"),
        "undefined": sum(1 for r in standing if r["verdict"] == "undefined"),
        "withdrawn": len(rows) - len(standing),
        "median_margin_points": median_margin,
    }


def gate_csv(report: GateReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "basis",
            "threshold_percent",
            "observed_percent",
            "margin_points",
            "numerator",
            "denominator",
            "verdict",
            "set_by",
            "withdrawn",
            "standing",
            "passed",
            "failed",
            "undefined",
            "median_margin_points",
        ]
    )
    for row in report["rows"]:
        observed = row["observed_percent"]
        margin = row["margin_points"]
        writer.writerow(
            [
                row["basis"],
                format(row["threshold_percent"], "f"),
                "" if observed is None else format(observed, "f"),
                "" if margin is None else format(margin, "f"),
                row["numerator"],
                row["denominator"],
                row["verdict"],
                _csv_cell(row["set_by"]),
                "yes" if row["withdrawn"] else "no",
                report["standing"],
                report["passed"],
                report["failed"],
                report["undefined"],
                ""
                if report["median_margin_points"] is None
                else format(report["median_margin_points"], "f"),
            ]
        )
    return out.getvalue()
