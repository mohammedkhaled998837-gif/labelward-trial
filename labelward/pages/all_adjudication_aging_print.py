"""Printable adjudication aging register across batches and CSV.

Both read the same per-batch adjudication_aging rows each batch
aging screen, print sheet, and CSV read, combined oldest first
at the as-of date the lead enters, so the paper queue cannot
disagree with the screens. The per-batch aging sheet covers one
batch each, so the blocking disagreements otherwise have no one
aged paper trace across the whole operation. There is no
default as-of and no preselected maximum wait: without an
as-of both refuse by name, and no row is called within or over
unless the lead enters her own maximum. Future-dated rows are
named with their negative age, never clamped, and stay out of
the within share; with nothing blocking the ages are undefined.
"""

from collections import Counter
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from statistics import mean, median
from typing import TYPE_CHECKING, Protocol

from ..adjudication_aging import (
    AGING_CSV_TAIL_HEADER,
    AgingReport,
    AgingRow,
    age_mad,
    age_quartiles,
    age_range,
    aging_csv_tail,
    checked_as_of,
    checked_max_wait,
)
from ..store_batches_types import BatchRow
from ..store_common import StoreError, _csv_cell, csv_text
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class AllAdjudicationAgingPrintStore4075(Protocol):
    def list_batches(self) -> list[BatchRow]: ...

    def adjudication_aging(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> AgingReport: ...


def _age_text4075(value: float | int | None) -> str:
    return "undefined" if value is None else f"{value:.2f}"


def median_all_blocking_per_batch(
    entries: Sequence[tuple[str, object]],
) -> Fraction | None:
    """Median blocking disagreement count per batch named in the
    register: each such batch weighted equally (batch names are
    unique, so counting by the printed name counts batches); the
    middle count, or the mean of the two middle counts for an
    even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch with no
    blocking disagreement is not in the register and is not
    invented as a zero; with nothing blocking at all the median
    is undefined, never 0. No typical blocking count is
    invented."""
    counts = sorted(Counter(name for name, _ in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_blocking_per_batch_text(
    entries: Sequence[tuple[str, object]],
) -> str:
    median = median_all_blocking_per_batch(entries)
    return "undefined" if median is None else f"{float(median):.2f}"


class AllAdjudicationAgingPrintPagesMixin4075:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllAdjudicationAgingPrintStore4075: ...

    def _all_adjudication_aging_register4075(
        self,
        as_of_text: str | None,
        max_wait_text: str | None,
    ) -> tuple[str, int | None, list[tuple[str, AgingRow]]]:
        entries: list[tuple[str, AgingRow]] = []
        checked_date = checked_as_of(as_of_text)
        max_wait = checked_max_wait(max_wait_text)
        as_of = None if checked_date is None else checked_date.isoformat()
        for batch in self.store.list_batches():
            report = self.store.adjudication_aging(
                batch["id"], as_of_text, max_wait_text
            )
            entries.extend((batch["name"], row) for row in report["rows"])
        if as_of is None:
            raise StoreError(
                "enter an as-of date first (?as_of=YYYY-MM-DD); "
                "there is no default and nothing was aged or exported"
            )
        entries.sort(key=lambda entry: (-entry[1]["age_days"], entry[0]))
        return as_of, max_wait, entries

    def _all_adjudication_aging_counts4075(
        self,
        entries: list[tuple[str, AgingRow]],
        max_wait: int | None,
    ) -> tuple[str, Decimal | None, int, int]:
        ages = [row["age_days"] for _, row in entries]
        within = sum(1 for _, row in entries if row["verdict"] == "within maximum")
        over = sum(1 for _, row in entries if row["verdict"] == "over maximum")
        future = sum(1 for age in ages if age < 0)
        judged = within + over
        percent = (
            (Decimal(within) * 100 / Decimal(judged)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if judged
            else None
        )
        percent_text = "undefined" if percent is None else f"{percent:.2f}%"
        quartiles = age_quartiles(ages)
        if max_wait is None:
            maximum_text = (
                "no maximum entered, so no row is called within or over; "
                f"share within {percent_text}"
            )
        else:
            maximum_text = (
                f"your maximum wait {max_wait} day(s): Within {within}, "
                f"Over {over}, share within {percent_text}"
            )
        counts_line = (
            f"Blocking {len(entries)}. "
            f"Batches {len({name for name, _ in entries})}. "
            f"Future-dated {future}. "
            f"oldest age {_age_text4075(max(ages) if ages else None)} "
            f"day(s), median age "
            f"{_age_text4075(float(median(ages)) if ages else None)} "
            f"day(s), mean age "
            f"{_age_text4075(float(mean(ages)) if ages else None)} "
            f"day(s), first quartile age "
            f"{_age_text4075(quartiles[0] if quartiles else None)} "
            f"day(s), third quartile age "
            f"{_age_text4075(quartiles[1] if quartiles else None)} "
            f"day(s), interquartile range "
            f"{_age_text4075(quartiles[2] if quartiles else None)} "
            f"day(s) (inclusive type-7 quartiles, Hyndman & Fan "
            f"1996), median absolute deviation "
            f"{_age_text4075(age_mad(ages))} day(s) "
            f"(Rousseeuw & Croux 1993), age range "
            f"{_age_text4075(age_range(ages))} day(s) (oldest "
            f"minus youngest signed age); {maximum_text}."
        )
        return counts_line, percent, within, over

    def all_adjudication_aging_print_page4075(
        self,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> bytes:
        """Every blocking disagreement aged on one clean sheet,
        oldest first; no form. Printing it adjudicates nothing."""
        as_of, max_wait, entries = self._all_adjudication_aging_register4075(
            as_of_text, max_wait_text
        )
        counts_line, _, _, _ = self._all_adjudication_aging_counts4075(
            entries, max_wait
        )
        csv_href = f"/all-adjudication-aging.csv?as_of={esc(as_of)}"
        if max_wait is not None:
            csv_href += f"&max_wait_days={max_wait}"
        rows = (
            "".join(
                f"<tr><td>{rank}</td>"
                f'<td dir="auto">{esc(name)}</td>'
                f'<td dir="auto">{esc(row["external_id"])}</td>'
                f"<td>{esc(row['disagreement_since'])}</td>"
                f"<td>{row['age_days']}</td>"
                f'<td dir="auto">{esc(row["verdict"])}</td>'
                f"<td>{row['days_over']}</td>"
                f'<td dir="auto">{esc(row["label_pair"])}</td>'
                f'<td dir="auto">{esc(row["answers"])}</td>'
                f'<td dir="auto">{esc(row["content"])}</td></tr>'
                for rank, (name, row) in enumerate(entries, 1)
            )
            or '<tr><td colspan="10">No disagreement is blocking '
            "delivery in any batch.</td></tr>"
        )
        body = (
            print_head("Printable adjudication aging across batches", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="{csv_href}">Download adjudication aging across
batches as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable adjudication aging across batches</h1>
<p>Aged at as-of {esc(as_of)}. {counts_line}
Median blocking disagreements per batch: {median_all_blocking_per_batch_text(entries)}
(the middle blocking disagreement count per batch named in
this register, each such batch weighted equally; a batch with
no blocking disagreement is not invented as a zero;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical blocking count
imposed). Each entry names
the batch as recorded now, the task, when the disagreement
became known, its age in whole days, the verdict against your
maximum (or named as none entered), days over, the labels, the
answers, and the content, oldest first, read now; a
future-dated row keeps its negative age and is named, never
clamped to zero, and printing this sheet adjudicates nothing.</p>
<table><tr><th>Rank</th><th>Batch</th><th>Task</th>
<th>Known since</th><th>Age (days)</th>
<th>Against your maximum</th><th>Days over</th><th>Labels</th>
<th>Answers</th><th>Content</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_adjudication_aging_csv4075(
        self,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> str:
        """One row per blocking disagreement, same rows as the
        sheet, as-of named on every row."""
        as_of, max_wait, entries = self._all_adjudication_aging_register4075(
            as_of_text, max_wait_text
        )
        _, percent, within, over = self._all_adjudication_aging_counts4075(
            entries, max_wait
        )
        quartiles = age_quartiles([row["age_days"] for _, row in entries])
        mad = age_mad([row["age_days"] for _, row in entries])
        span = age_range([row["age_days"] for _, row in entries])
        return csv_text(
            [
                "rank",
                "batch",
                "task",
                *AGING_CSV_TAIL_HEADER,
                "median_all_blocking_per_batch",
            ],
            (
                [
                    rank,
                    _csv_cell(name),
                    _csv_cell(row["external_id"]),
                    *aging_csv_tail(
                        row,
                        as_of,
                        len(entries),
                        max_wait,
                        within,
                        over,
                        "" if percent is None else f"{percent:.2f}",
                        _csv_cell(row["verdict"]),
                        quartiles,
                        mad,
                        span,
                    ),
                    median_all_blocking_per_batch_text(entries),
                ]
                for rank, (name, row) in enumerate(entries, 1)
            ),
            lineterminator="\n",
        )
