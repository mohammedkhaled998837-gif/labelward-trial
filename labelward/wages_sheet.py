"""Pay-statements list rows: one set for screen, print and CSV.

The Hours and pay screen, its printable list and its CSV download
all read the same statements, so the paper copy can never disagree
with the screen. A cancelled statement stays named with its
recorded reason, as on screen, and is outside the active totals.
Active totals are summed per currency exactly as declared; the
program invents no exchange rate and no cross-currency sum. The
CSV closes with one Total line per currency carrying those same
active totals, so its printed active lines sum to a printed
total instead of leaving the reader to sum them and skip the
cancelled rows by hand.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from decimal import Decimal, localcontext
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell
from .store_wages import WageStatementRow, exact_sum


class WageListRow(TypedDict):
    """One statement row every rendering shares."""

    statement: int
    period_start: str
    period_end: str
    currency: str
    total_hours: str
    total_pay: str
    standing: str


class WageCurrencyTotal(TypedDict):
    """Active totals in one declared currency."""

    currency: str
    statements: int
    total_hours: str
    total_pay: str
    median_statement_pay: str
    median_statement_hours: str


def wage_list_rows(statements: Sequence[WageStatementRow]) -> list[WageListRow]:
    rows: list[WageListRow] = []
    for statement in statements:
        standing = (
            f"cancelled: {statement['cancel_reason']}"
            if statement["cancelled_at"]
            else "active"
        )
        rows.append(
            {
                "statement": statement["id"],
                "period_start": statement["period_start"],
                "period_end": statement["period_end"],
                "currency": statement["currency"],
                "total_hours": statement["total_hours"],
                "total_pay": statement["total_pay"],
                "standing": standing,
            }
        )
    return rows


def _median_decimal(values: list[Decimal]) -> str:
    """Middle active statement value (mean of the two middle
    values for an even count), exact Decimal, after the
    NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location. No typical value is invented."""
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return format(ordered[middle], "f")
    pair_sum = exact_sum([ordered[middle - 1], ordered[middle]])
    with localcontext() as context:
        context.prec = len(pair_sum.as_tuple().digits) + 2
        return format(pair_sum / 2, "f")


def wage_currency_totals(rows: Sequence[WageListRow]) -> list[WageCurrencyTotal]:
    totals: dict[str, WageCurrencyTotal] = {}
    pays: dict[str, list[Decimal]] = {}
    hours: dict[str, list[Decimal]] = {}
    for row in rows:
        if row["standing"] != "active":
            continue
        pays.setdefault(row["currency"], []).append(Decimal(row["total_pay"]))
        hours.setdefault(row["currency"], []).append(Decimal(row["total_hours"]))
        total = totals.setdefault(
            row["currency"],
            {
                "currency": row["currency"],
                "statements": 0,
                "total_hours": "0",
                "total_pay": "0",
                "median_statement_pay": "",
                "median_statement_hours": "",
            },
        )
        total["statements"] += 1
        total["total_hours"] = format(
            exact_sum([Decimal(total["total_hours"]), Decimal(row["total_hours"])]),
            "f",
        )
        total["total_pay"] = format(
            exact_sum([Decimal(total["total_pay"]), Decimal(row["total_pay"])]),
            "f",
        )
    for currency, total in totals.items():
        total["median_statement_pay"] = _median_decimal(pays[currency])
        total["median_statement_hours"] = _median_decimal(hours[currency])
    return list(totals.values())


def wage_list_csv(rows: Sequence[WageListRow]) -> bytes:
    totals = wage_currency_totals(rows)
    medians = {total["currency"]: total["median_statement_pay"] for total in totals}
    median_hours = {
        total["currency"]: total["median_statement_hours"] for total in totals
    }
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "statement",
            "period_start",
            "period_end",
            "currency",
            "total_hours",
            "total_pay",
            "median_statement_pay",
            "median_statement_hours",
            "standing",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["statement"],
                _csv_cell(row["period_start"]),
                _csv_cell(row["period_end"]),
                _csv_cell(row["currency"]),
                row["total_hours"],
                row["total_pay"],
                medians.get(row["currency"], ""),
                median_hours.get(row["currency"], ""),
                _csv_cell(row["standing"]),
            ]
        )
    for total in totals:
        writer.writerow(
            [
                "Total",
                "",
                "",
                _csv_cell(total["currency"]),
                total["total_hours"],
                total["total_pay"],
                total["median_statement_pay"],
                total["median_statement_hours"],
                f"active total ({total['statements']} statements)",
            ]
        )
    return out.getvalue().encode()
