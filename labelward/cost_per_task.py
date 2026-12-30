"""Cost per final task from wage statements the leader selects.

The leader picks which pay statements belong to a batch's work;
nothing is preselected, because no source can know which period
paid for which batch. Cost per final task is the selected
statements' total pay divided by the batch's final tasks, Decimal
end to end, rounded half-up to 4 places for display with the exact
inputs beside it. Each selected statement also shows its share of
the selected pay, half-up to 2 places; a zero selected total makes
the share undefined, never an invented 0% or 100%. No finals means
undefined, never 0. Statements in different currencies are refused
by name rather than added together at an invented rate, and a
median share of the selected statements (the middle share, or
the mean of the two middle shares for an even count, after the
NIST/SEMATECH e-Handbook 1.3.5.1) stands beside the shares,
undefined when no share is defined. A cancelled statement is
refused until restored, as its accountant export is.
"""

import io
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell
from .store_wages import (
    WageStatementRow,
    _exact_context,
    exact_percent,
    exact_quantize,
    exact_sum,
)


class CostStatementRow(TypedDict):
    """One selected statement as it enters the cost."""

    statement_id: int
    period_start: str
    period_end: str
    currency: str
    total_hours: str
    total_pay: Decimal
    share_percent: Decimal | None


class CostPerTaskReport(TypedDict):
    """Selected pay over final tasks; cost undefined at zero finals."""

    final_total: int
    statements: list[CostStatementRow]
    currency: str | None
    total_pay: Decimal
    cost_per_final_task: Decimal | None
    median_selected_share_percent: Decimal | None


def cost_per_task_report(
    final_total: int, statements: list[WageStatementRow]
) -> CostPerTaskReport:
    """Divide selected pay by finals, refusing unusable selections."""
    currencies: set[str] = set()
    pays: list[Decimal] = []
    for statement in statements:
        if statement["cancelled_at"]:
            raise StoreError(
                f"statement {statement['id']} is cancelled; restore it "
                "before counting its pay, or leave it unselected; "
                "nothing was computed or exported"
            )
        currencies.add(statement["currency"])
        pays.append(Decimal(statement["total_pay"]))
    if len(currencies) > 1:
        raise StoreError(
            "selected statements are in different currencies ("
            + ", ".join(sorted(currencies))
            + "); their pay is not added together at an invented "
            "rate, so nothing was computed or exported"
        )
    total_pay = exact_sum(pays)
    rows: list[CostStatementRow] = [
        {
            "statement_id": statement["id"],
            "period_start": statement["period_start"],
            "period_end": statement["period_end"],
            "currency": statement["currency"],
            "total_hours": statement["total_hours"],
            "total_pay": pay,
            "share_percent": (exact_percent(pay, total_pay) if total_pay else None),
        }
        for statement, pay in zip(statements, pays, strict=True)
    ]
    # Median share of the selected statements (the middle share,
    # or the mean of the two middle shares for an even count),
    # after the NIST/SEMATECH e-Handbook of Statistical Methods,
    # 1.3.5.1 Measures of Location. Undefined when no share is
    # defined (a zero selected total), never 0, and no typical
    # share is invented.
    shares = sorted(
        row["share_percent"] for row in rows if row["share_percent"] is not None
    )
    if shares:
        middle = len(shares) // 2
        if len(shares) % 2:
            median_share = shares[middle]
        else:
            median_share = ((shares[middle - 1] + shares[middle]) / 2).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
    else:
        median_share = None
    if statements and final_total:
        with _exact_context(total_pay, places=4):
            cost = exact_quantize(total_pay / Decimal(final_total), 4)
    else:
        cost = None
    return {
        "final_total": final_total,
        "statements": rows,
        "currency": next(iter(currencies), None),
        "total_pay": total_pay,
        "cost_per_final_task": cost,
        "median_selected_share_percent": median_share,
    }


def cost_per_task_csv(report: CostPerTaskReport) -> str:
    """One row per selected statement; refuses an empty selection."""
    if not report["statements"]:
        raise StoreError(
            "select at least one wage statement first; there is no "
            "default selection and nothing was exported"
        )
    cost = report["cost_per_final_task"]
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "statement_id",
            "period_start",
            "period_end",
            "currency",
            "statement_total_hours",
            "statement_total_pay",
            "share_of_selected_pay_percent",
            "selected_total_pay",
            "final_total",
            "cost_per_final_task",
            "median_selected_share_percent",
        ]
    )
    for row in report["statements"]:
        writer.writerow(
            [
                row["statement_id"],
                row["period_start"],
                row["period_end"],
                _csv_cell(row["currency"]),
                row["total_hours"],
                format(row["total_pay"], "f"),
                (
                    "undefined"
                    if row["share_percent"] is None
                    else format(row["share_percent"], "f")
                ),
                format(report["total_pay"], "f"),
                report["final_total"],
                "undefined" if cost is None else format(cost, "f"),
                (
                    "undefined"
                    if report["median_selected_share_percent"] is None
                    else format(report["median_selected_share_percent"], "f")
                ),
            ]
        )
    return out.getvalue()
