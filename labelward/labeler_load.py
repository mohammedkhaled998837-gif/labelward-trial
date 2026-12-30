"""Open load per labeler against a capacity the lead declares.

Open load is pending plus rework assignments across every live
batch; submitted and cancelled work is not load, gold and
excluded tasks never enter, and open assignments left in an
archived batch are named beside the totals, never counted as
load (the caller passes live counts plus that archived count).
There is no default or sourced capacity: the lead writes one
``labeler=capacity`` line per labeler they want judged, and a
labeler with no line stays visible as "no capacity declared"
with utilization undefined, never 0. A capacity of zero with
open work is over, with utilization undefined rather than a
division by zero. Each row also carries that labeler's share of
the total open load in percent, so who carries the load is
visible beside utilization; with no open assignments at all the
share is undefined, never 0 or 100, and no target share is
assumed. The report also carries the median open load across
the roster labelers, each weighing equally including one with
nothing open: the middle open load of the ordered loads, the
mean of the two middle values for an even count, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. An empty roster is undefined, never 0;
a roster with no open work has a real median of 0.00. No
typical-load target is assumed.
"""

import io
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell

HUNDRED = Decimal(100)
CENT = Decimal("0.01")


class LoadRow(TypedDict):
    """One labeler: open load and, if declared, capacity."""

    labeler: str
    pending: int
    rework: int
    open: int
    capacity: int | None
    headroom: int | None
    utilization_percent: Decimal | None
    share_of_open_load_percent: Decimal | None
    status: str


class LoadReport(TypedDict):
    """Totals over declared capacities, archived open beside."""

    capacities_entered: bool
    open_total: int
    capacity_total: int
    headroom_total: int
    over_count: int
    archived_open: int
    median_open_load: Decimal | None
    rows: list[LoadRow]


def parse_capacities(text: str | None, roster: list[str]) -> dict[str, int] | None:
    """The lead's declared capacities by roster name, or a refusal.

    Absence is not an error: the screen shows open load and asks.
    A malformed line, a blank capacity, a labeler written twice,
    a name nobody on the roster carries, or a capacity that is
    not a whole non-negative number is refused by name.
    """
    if text is None or not text.strip():
        return None
    by_folded = {name.casefold(): name for name in roster}
    capacities: dict[str, int] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        # Split from the right: a labeler name may itself
        # contain "=", and the capacity is the last field.
        name, sep, value = line.rpartition("=")
        name = name.strip()
        value = value.strip()
        if not sep or not name:
            raise StoreError(
                f"capacity line {line!r} is not labeler=capacity; "
                "nothing was compared or exported"
            )
        canonical = by_folded.get(name.casefold())
        if canonical is None:
            raise StoreError(
                f"capacity names {name!r}, who is not a labeler on "
                "the roster; nothing was compared or exported"
            )
        if canonical in capacities:
            raise StoreError(
                f"capacity for {canonical!r} is written twice; "
                "nothing was compared or exported"
            )
        if not value:
            raise StoreError(
                f"capacity for {canonical!r} is blank; declare a "
                "whole number of open tasks, nothing was compared "
                "or exported"
            )
        sign = value[:1] if value[:1] in ("+", "-") else ""
        digits = value[len(sign) :]
        # isdecimal, not isdigit: a superscript two is a digit
        # character int() rejects, and it must be refused by
        # name here, not crash the page. Arabic-Indic digits
        # stay readable, as before.
        if not digits.isdecimal():
            raise StoreError(
                f"capacity for {canonical!r} is {value!r}, not a "
                "whole number; nothing was compared or exported"
            )
        # Leading zeros (either digit set) are padding, not
        # size: 5000 zeros before 5 is the capacity 5. What
        # remains is the size; more than 18 significant digits
        # is no task count and is refused by name instead of
        # crashing int conversion or the printed headroom.
        significant = digits.lstrip("0\u0660")
        if len(significant) > 18:
            raise StoreError(
                f"capacity for {canonical!r} has "
                f"{len(significant)} digits, too large for a "
                "task count; nothing was compared or exported"
            )
        capacity = int(sign + (significant or "0"), 10)
        if capacity < 0:
            raise StoreError(
                f"capacity for {canonical!r} is {capacity}, "
                "negative; nothing was compared or exported"
            )
        capacities[canonical] = capacity
    return capacities


def load_report(
    roster: list[str],
    counts: dict[str, dict[str, int]],
    archived_open: int,
    capacities: dict[str, int] | None,
) -> LoadReport:
    """Open load per roster labeler, judged only if declared."""
    rows: list[LoadRow] = []
    open_total = sum(
        counts.get(name, {}).get("pending", 0) + counts.get(name, {}).get("rework", 0)
        for name in roster
    )
    for name in sorted(roster, key=str.casefold):
        by_status = counts.get(name, {})
        pending = by_status.get("pending", 0)
        rework = by_status.get("rework", 0)
        open_load = pending + rework
        capacity = capacities.get(name) if capacities is not None else None
        if capacity is None:
            headroom = None
            utilization = None
            status = "no capacity declared"
        else:
            headroom = capacity - open_load
            utilization = (
                (Decimal(open_load) * HUNDRED / Decimal(capacity)).quantize(
                    CENT, rounding=ROUND_HALF_UP
                )
                if capacity
                else None
            )
            if open_load > capacity:
                status = "over"
            elif open_load == capacity:
                status = "at capacity"
            else:
                status = "room"
        rows.append(
            {
                "labeler": name,
                "pending": pending,
                "rework": rework,
                "open": open_load,
                "capacity": capacity,
                "headroom": headroom,
                "utilization_percent": utilization,
                "share_of_open_load_percent": (
                    (Decimal(open_load) * HUNDRED / Decimal(open_total)).quantize(
                        CENT, rounding=ROUND_HALF_UP
                    )
                    if open_total
                    else None
                ),
                "status": status,
            }
        )
    declared = [row for row in rows if row["capacity"] is not None]
    ordered = sorted(row["open"] for row in rows)
    if not ordered:
        median_open_load = None
    elif len(ordered) % 2:
        median_open_load = Decimal(ordered[len(ordered) // 2]).quantize(CENT)
    else:
        middle = len(ordered) // 2
        median_open_load = (
            (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2
        ).quantize(CENT)
    return {
        "capacities_entered": capacities is not None,
        "open_total": open_total,
        "capacity_total": sum(row["capacity"] or 0 for row in declared),
        "headroom_total": sum(row["headroom"] or 0 for row in declared),
        "over_count": sum(1 for row in rows if row["status"] == "over"),
        "archived_open": archived_open,
        "median_open_load": median_open_load,
        "rows": rows,
    }


def load_csv(report: LoadReport) -> str:
    """The comparison as CSV; refuses without declared capacities."""
    if not report["capacities_entered"]:
        raise StoreError(
            "declare capacities first (labeler=capacity lines); "
            "there is no default and nothing was exported"
        )
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "labeler",
            "pending",
            "rework",
            "open",
            "capacity",
            "headroom",
            "utilization_percent",
            "share_of_open_load_percent",
            "median_open_load",
            "status",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["labeler"]),
                row["pending"],
                row["rework"],
                row["open"],
                "" if row["capacity"] is None else row["capacity"],
                "" if row["headroom"] is None else row["headroom"],
                "undefined"
                if row["utilization_percent"] is None
                else f"{row['utilization_percent']:.2f}",
                "undefined"
                if row["share_of_open_load_percent"] is None
                else f"{row['share_of_open_load_percent']:.2f}",
                "undefined"
                if report["median_open_load"] is None
                else f"{report['median_open_load']:.2f}",
                row["status"],
            ]
        )
    return out.getvalue()
