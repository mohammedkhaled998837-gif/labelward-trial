"""Batch completion forecast from remaining work and the QA
lead's own daily rates. No rate and no start date is invented:
a labeler with remaining work and no declared positive rate
refuses the forecast by name instead of assuming one."""

import datetime
import io
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Protocol, TypedDict

from .csv_writer import csv_writer
from .store_batches_types import BatchRow
from .store_common import StoreError, _csv_cell
from .store_contract import StoreContract


class CapacityRow(TypedDict):
    labeler_id: int
    labeler_name: str
    labeler_status: str
    pending: int
    rework: int
    remaining: int


class CapacityRemaining(TypedDict):
    rows: list[CapacityRow]
    total_remaining: int
    unassigned: int
    open_disagreements: int


class CapacityForecastRow(CapacityRow):
    rate: str
    days: int
    finish: str


class CapacityForecast(TypedDict):
    start: str
    rows: list[CapacityForecastRow]
    total_remaining: int
    unassigned: int
    open_disagreements: int
    days: int
    median_days: Decimal | None
    median_remaining: Decimal | None
    finish: str | None
    bottleneck: list[str]


class _CapacityStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...


def _median_count(values: list[int]) -> Decimal | None:
    """Median of the counts, every value weighted equally: the
    middle value of the ordered counts, or the mean of the two
    middle values for an even count, after the NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location. Undefined when there are no values."""
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        median = Decimal(ordered[middle])
    else:
        median = (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2
    return median.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _median_days(rows: list[CapacityForecastRow]) -> Decimal | None:
    """Median forecast days, every labeler weighted equally.
    Undefined when no assigned work remains; no target days
    value is invented."""
    return _median_count([row["days"] for row in rows])


def _median_remaining(rows: list[CapacityForecastRow]) -> Decimal | None:
    """Median remaining tasks per labeler with remaining work,
    every such labeler weighted equally, beside the total
    remaining and the median labeler days. Only labelers with
    pending or rework work are rows here, so a labeler with
    nothing left stays out rather than counting as zero.
    Undefined when no assigned work remains; no typical
    remaining count is invented."""
    return _median_count([row["remaining"] for row in rows])


class StoreCapacityMixin(StoreContract):
    def capacity_remaining(self, batch_id: int) -> CapacityRemaining:
        if not self.get_batch(batch_id):
            raise StoreError(f"batch {batch_id} does not exist")
        rows: list[CapacityRow] = []
        for row in self.db.execute(
            "SELECT a.labeler_id, l.name AS labeler_name, "
            "l.status AS labeler_status, "
            "SUM(a.status = 'pending') AS pending, "
            "SUM(a.status = 'rework') AS rework "
            "FROM assignments a "
            "JOIN labelers l ON l.id = a.labeler_id "
            "JOIN items i ON i.id = a.item_id "
            "WHERE a.batch_id = ? AND a.status IN ('pending', 'rework') "
            "AND NOT EXISTS (SELECT 1 FROM gold_tasks g "
            "WHERE g.item_id = i.id) "
            "AND NOT EXISTS (SELECT 1 FROM exclusions e "
            "WHERE e.item_id = i.id) "
            "GROUP BY a.labeler_id, l.name, l.status ORDER BY l.name",
            (batch_id,),
        ):
            pending = int(row["pending"] or 0)
            rework = int(row["rework"] or 0)
            rows.append(
                {
                    "labeler_id": int(row["labeler_id"]),
                    "labeler_name": str(row["labeler_name"]),
                    "labeler_status": str(row["labeler_status"]),
                    "pending": pending,
                    "rework": rework,
                    "remaining": pending + rework,
                }
            )
        unassigned = int(
            self.db.execute(
                "SELECT COUNT(*) AS n FROM items i WHERE i.batch_id = ? "
                "AND NOT EXISTS (SELECT 1 FROM gold_tasks g "
                "WHERE g.item_id = i.id) "
                "AND NOT EXISTS (SELECT 1 FROM exclusions e "
                "WHERE e.item_id = i.id) "
                "AND NOT EXISTS (SELECT 1 FROM assignments a "
                "WHERE a.item_id = i.id AND a.status != 'cancelled')",
                (batch_id,),
            ).fetchone()["n"]
        )
        disagreements = int(
            self.db.execute(
                "SELECT COUNT(*) AS n FROM items i WHERE i.batch_id = ? "
                "AND NOT EXISTS (SELECT 1 FROM gold_tasks g "
                "WHERE g.item_id = i.id) "
                "AND NOT EXISTS (SELECT 1 FROM exclusions e "
                "WHERE e.item_id = i.id) "
                "AND NOT EXISTS (SELECT 1 FROM adjudications j "
                "WHERE j.item_id = i.id) "
                "AND (SELECT COUNT(DISTINCT s.label) FROM submissions s "
                "WHERE s.item_id = i.id AND s.status = 'submitted' "
                "AND s.label IS NOT NULL) >= 2",
                (batch_id,),
            ).fetchone()["n"]
        )
        return {
            "rows": rows,
            "total_remaining": sum(r["remaining"] for r in rows),
            "unassigned": unassigned,
            "open_disagreements": disagreements,
        }

    def capacity_forecast(
        self,
        batch_id: int,
        start_text: str,
        rates: dict[int, str],
    ) -> CapacityForecast:
        remaining = self.capacity_remaining(batch_id)
        try:
            start = datetime.date.fromisoformat((start_text or "").strip())
        except ValueError:
            raise StoreError(
                "choose a start date (YYYY-MM-DD) for the forecast; "
                "the program does not choose one"
            ) from None
        forecast_rows: list[CapacityForecastRow] = []
        for row in remaining["rows"]:
            if row["labeler_status"] == "left":
                raise StoreError(
                    f"{row['labeler_name']} left the team and still has "
                    f"{row['remaining']} remaining task(s) in this batch; "
                    "reassign that work or record the labeler active "
                    "again before forecasting, so no finish date assumes "
                    "a departed labeler does it"
                )
            rate_text = (rates.get(row["labeler_id"]) or "").strip()
            try:
                rate = Decimal(rate_text)
            except InvalidOperation:
                rate = Decimal(0)
            if not rate.is_finite() or rate <= 0:
                raise StoreError(
                    f"enter a daily rate above zero for "
                    f"{row['labeler_name']} ({row['remaining']} tasks "
                    "remaining); no rate is assumed"
                )
            # Exact days from the typed rate: 21 tasks at 0.35 a
            # day is 60 days exactly, where binary float division
            # lands just above 60 and ceil adds a day. A rate at
            # or above the remaining count finishes in one day,
            # and a rate needing more days than a writable date
            # can hold refuses below, so neither extreme is ever
            # turned into a giant exact fraction.
            if rate >= row["remaining"]:
                days = 1
            elif rate * 3652059 < row["remaining"]:
                days = 3652060
            else:
                exact = Fraction(row["remaining"], 1) / Fraction(rate)
                days = -(-exact.numerator // exact.denominator)
            try:
                finish = (start + datetime.timedelta(days=days - 1)).isoformat()
            except OverflowError:
                raise StoreError(
                    f"the daily rate for {row['labeler_name']} "
                    f"({rate_text} tasks/day for {row['remaining']} "
                    "tasks remaining) puts the finish beyond a "
                    "writable date; enter a larger rate or an "
                    "earlier start date"
                ) from None
            forecast_rows.append(
                {
                    **row,
                    "rate": rate_text,
                    "days": days,
                    "finish": finish,
                }
            )
        days = max((r["days"] for r in forecast_rows), default=0)
        return {
            "start": start.isoformat(),
            "rows": forecast_rows,
            "total_remaining": remaining["total_remaining"],
            "unassigned": remaining["unassigned"],
            "open_disagreements": remaining["open_disagreements"],
            "days": days,
            "median_days": _median_days(forecast_rows),
            "median_remaining": _median_remaining(forecast_rows),
            "finish": (
                (start + datetime.timedelta(days=days - 1)).isoformat()
                if days
                else None
            ),
            # The labeler(s) whose own finish is the batch finish:
            # everyone at the maximum days, ties all named, in the
            # row order shown. Nobody when no work remains.
            "bottleneck": [
                r["labeler_name"] for r in forecast_rows if r["days"] == days
            ]
            if days
            else [],
        }

    def capacity_csv(
        self, batch_id: int, start_text: str, rates: dict[int, str]
    ) -> bytes:
        forecast = self.capacity_forecast(batch_id, start_text, rates)
        buffer = io.StringIO()
        writer = csv_writer(buffer)
        writer.writerow(
            [
                "labeler",
                "pending",
                "rework",
                "remaining",
                "daily_rate",
                "days",
                "finish",
            ]
        )
        for row in forecast["rows"]:
            writer.writerow(
                [
                    _csv_cell(row["labeler_name"]),
                    row["pending"],
                    row["rework"],
                    row["remaining"],
                    _csv_cell(row["rate"]),
                    row["days"],
                    row["finish"],
                ]
            )
        writer.writerow(
            [
                "Batch finish",
                "",
                "",
                forecast["total_remaining"],
                "",
                forecast["days"],
                forecast["finish"] or "",
            ]
        )
        writer.writerow(
            [
                "Finish determined by",
                _csv_cell(", ".join(forecast["bottleneck"])),
            ]
        )
        median_days = forecast["median_days"]
        writer.writerow(
            [
                "Median labeler days",
                "" if median_days is None else format(median_days, "f"),
            ]
        )
        median_remaining = forecast["median_remaining"]
        writer.writerow(
            [
                "Median remaining per labeler",
                "" if median_remaining is None else format(median_remaining, "f"),
            ]
        )
        writer.writerow(["Start date", forecast["start"]])
        writer.writerow(["Unassigned tasks", forecast["unassigned"]])
        writer.writerow(["Open disagreements", forecast["open_disagreements"]])
        return buffer.getvalue().encode("utf-8")
