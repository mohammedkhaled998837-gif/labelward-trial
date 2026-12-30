"""Standing/open counts and the shared queue CSV tail."""

from collections import Counter
from collections.abc import Callable, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict, TypeVar

from .store_common import _csv_cell


class QueueRowBase(TypedDict):
    """The assignment fields every queue entry carries."""

    assigned_date: str
    note: str
    state: str
    done_date: str | None
    done_by: str | None
    done_note: str | None
    withdrawn: bool


RowT = TypeVar("RowT", bound=QueueRowBase)

QUEUE_CSV_TAIL_HEADER = [
    "assigned_date",
    "note",
    "state",
    "done_date",
    "done_by",
    "done_note",
    "withdrawn",
    "standing",
    "open",
    "done",
    "percent_done",
]


def queue_csv_tail(
    row: QueueRowBase,
    standing: int,
    open_count: int,
    done: int,
    percent_done: Decimal | None,
) -> list[object]:
    """The assignment and count fields every queue CSV row ends
    with, after its own leading task columns."""
    return [
        row["assigned_date"],
        _csv_cell(row["note"]),
        row["state"],
        row["done_date"] or "",
        _csv_cell(row["done_by"] or ""),
        _csv_cell(row["done_note"] or ""),
        "yes" if row["withdrawn"] else "no",
        standing,
        open_count,
        done,
        "" if percent_done is None else format(percent_done, "f"),
    ]


def queue_standing_open(
    rows: Sequence[RowT],
) -> tuple[list[RowT], list[RowT]]:
    """The standing entries and, of those, the open ones."""
    standing = [r for r in rows if not r["withdrawn"]]
    return standing, [r for r in standing if r["state"] == "open"]


def queue_percent_done(standing: int, done: int) -> Decimal | None:
    """The share done of the standing entries; with nothing
    standing it is undefined, never 0."""
    if not standing:
        return None
    return (Decimal(done) * 100 / Decimal(standing)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


class QueueReportCounts(TypedDict):
    """The standing/open/done counts both queue reports carry."""

    standing: int
    open: int
    done: int
    withdrawn: int
    percent_done: Decimal | None
    median_days_to_finish: Decimal | None


def median_days_to_finish(rows: Sequence[QueueRowBase]) -> Decimal | None:
    """Median done-minus-assigned days of the standing done
    entries: the middle value, or the mean of the two middle
    values for an even count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location);
    undefined when nothing is done, never 0, and no
    finish-time target is invented."""
    days = sorted(
        (
            date.fromisoformat(row["done_date"] or "")
            - date.fromisoformat(row["assigned_date"])
        ).days
        for row in rows
        if row["state"] == "done" and row["done_date"]
    )
    if not days:
        return None
    middle = len(days) // 2
    if len(days) % 2:
        return Decimal(days[middle]).quantize(Decimal("0.1"))
    return (Decimal(days[middle - 1] + days[middle]) / 2).quantize(Decimal("0.1"))


def queue_report_counts(
    rows: Sequence[QueueRowBase],
    standing: Sequence[QueueRowBase],
    open_rows: Sequence[QueueRowBase],
) -> QueueReportCounts:
    """Standing/open/done counts beside the median finish."""
    done = sum(1 for r in standing if r["state"] == "done")
    return {
        "standing": len(standing),
        "open": len(open_rows),
        "done": done,
        "withdrawn": len(rows) - len(standing),
        "percent_done": queue_percent_done(len(standing), done),
        "median_days_to_finish": median_days_to_finish(standing),
    }


def median_finish_phrase(median: Decimal | None) -> str:
    if median is None:
        return "median days to finish undefined (nothing done yet)"
    return f"median {format(median, 'f')} days to finish"


def queue_report_parts(
    rows: Sequence[RowT],
    person_of: Callable[[RowT], str],
    external_id_of: Callable[[RowT], str],
) -> tuple[QueueReportCounts, dict[str, int], list[str]]:
    """Report counts, open entries by person in row order, and the
    sorted open external ids, for either queue."""
    standing, open_rows = queue_standing_open(rows)
    by_person = dict(Counter(person_of(r) for r in open_rows))
    counts = queue_report_counts(rows, standing, open_rows)
    return counts, by_person, sorted(external_id_of(r) for r in open_rows)
