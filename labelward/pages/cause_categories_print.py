"""Printable cause-category register (Repeated errors screen).

Both read the same store.list_cause_categories rows as the
screen's "Your cause categories" section, with in-use counts
from the same store.error_patterns the screen reads, so the
paper register cannot disagree with the screen; the printable
repeated-errors sheet carries patterns and cause counts, not
this register of who named each category and when.
"""

import csv
import io
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_instructions_causes import CauseCategoryRow
from ..store_training import ErrorPatterns
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class CauseCategoriesPrintStore(Protocol):
    def list_cause_categories(self) -> list[CauseCategoryRow]: ...

    def error_patterns(
        self,
        batch_id: int | None = None,
        batch_ids: list[int] | None = None,
    ) -> ErrorPatterns: ...


def _median_category_count(counts: list[int]) -> Fraction | None:
    ordered = sorted(counts)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Fraction(ordered[middle])
    return Fraction(ordered[middle - 1] + ordered[middle], 2)


def median_category_errors(counts: list[int]) -> Fraction | None:
    """Middle categorised-error count per named cause category.

    The median is the middle per-category count (the mean of the
    two middle counts for an even number of named categories),
    after the NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location. Every named category weighs
    equally, including a not-used-yet category at a real 0;
    uncategorised errors stay outside. No named category means
    undefined, never 0, and no typical category size is imposed.
    """
    return _median_category_count(counts)


def median_category_patterns(counts: list[int]) -> Fraction | None:
    """Middle error-pattern count per named cause category.

    The median is the middle per-category pattern count (the
    mean of the two middle counts for an even number of named
    categories), after the NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location. Every
    named category weighs equally, including a not-used-yet
    category at a real 0; uncategorised patterns stay outside.
    No named category means undefined, never 0, and no typical
    category pattern count is imposed.
    """
    return _median_category_count(counts)


def median_category_errors_text(counts: list[int]) -> str:
    median = median_category_errors(counts)
    value = "undefined" if median is None else f"{float(median):.2f}"
    return (
        f"Median categorised errors per named category: {value} "
        "(the middle per-category count, the mean of the two middle "
        "counts for an even number of named categories, each named "
        "category weighing equally including a not-used-yet category "
        "at 0; uncategorised errors stay outside; NIST/SEMATECH "
        "e-Handbook of Statistical Methods, 1.3.5.1 Measures of "
        "Location; no typical category size is imposed, and no "
        "named category means undefined, never 0)."
    )


def median_category_patterns_text(counts: list[int]) -> str:
    median = median_category_patterns(counts)
    value = "undefined" if median is None else f"{float(median):.2f}"
    return (
        f"Median error patterns per named category: {value} "
        "(the middle per-category pattern count, the mean of the "
        "two middle counts for an even number of named categories, "
        "each named category weighing equally including a "
        "not-used-yet category at 0; uncategorised patterns stay "
        "outside; NIST/SEMATECH e-Handbook of Statistical Methods, "
        "1.3.5.1 Measures of Location; no typical category pattern "
        "count is imposed, and no named category means undefined, "
        "never 0)."
    )


class CauseCategoriesPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> CauseCategoriesPrintStore: ...

    def _category_rows(
        self,
    ) -> list[tuple[CauseCategoryRow, int, int, str]]:
        patterns = self.store.error_patterns()["patterns"]
        rows = []
        for category in self.store.list_cause_categories():
            used = [p for p in patterns if p["cause"] == category["name"]]
            errors = sum(p["count"] for p in used)
            rows.append(
                (
                    category,
                    len(used),
                    errors,
                    "in use" if used else "not used yet",
                )
            )
        return rows

    def cause_categories_print_page(self) -> bytes:
        """The category register as a clean printed sheet: every
        category as named, in use or not used yet named as such,
        no form. Causes are the lead's own taxonomy; printing
        records and clears nothing."""
        rows = self._category_rows()
        in_use = sum(1 for _, _, _, standing in rows if standing == "in use")
        categorised = sum(errors for _, _, errors, _ in rows)
        body_rows = (
            "".join(
                f"<tr><td>#{category['id']}</td>"
                f'<td dir="auto">{esc(category["name"])}</td>'
                f"<td>{esc(standing)}</td>"
                f"<td>{pattern_count}</td>"
                f"<td>{errors}</td>"
                f'<td dir="auto">{esc(category["created_by"])}</td>'
                f"<td>{esc(category['created_at'])}</td></tr>"
                for category, pattern_count, errors, standing in rows
            )
            or '<tr><td colspan="7">No cause categories yet.</td></tr>'
        )
        body = (
            print_head("Printable cause categories", "56rem")
            + f"""<p class="no-print"><a href="/errors">Back to repeated errors</a>
<a href="/errors/categories.csv">Download cause categories as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable cause categories</h1>
<p>Categories {len(rows)}. In use {in_use}.
Not used yet {len(rows) - in_use}.
Categorised errors {categorised}.
{esc(median_category_errors_text([errors for _, _, errors, _ in rows]))}
{esc(median_category_patterns_text([patterns for _, patterns, _, _ in rows]))}
The same register as the Repeated errors screen, read now;
causes are the lead's own taxonomy, named by the lead, and a
category nobody has recorded yet is named not used yet, never
dropped. Printing it records and clears nothing.</p>
<table><tr><th>Category</th><th>Name</th><th>Standing</th>
<th>Patterns</th><th>Errors</th><th>Named by</th><th>When</th></tr>
{body_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def cause_categories_csv(self) -> str:
        """One row per category, same rows as the sheet."""
        rows = self._category_rows()
        median = median_category_errors([errors for _, _, errors, _ in rows])
        median_text = "" if median is None else f"{float(median):.2f}"
        patterns_median = median_category_patterns(
            [patterns for _, patterns, _, _ in rows]
        )
        patterns_median_text = (
            "" if patterns_median is None else f"{float(patterns_median):.2f}"
        )
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "category",
                "name",
                "standing",
                "patterns",
                "errors",
                "named_by",
                "created_at",
                "median_category_errors",
                "median_category_patterns",
            ]
        )
        for category, pattern_count, errors, standing in rows:
            writer.writerow(
                [
                    category["id"],
                    _csv_cell(category["name"]),
                    standing,
                    pattern_count,
                    errors,
                    _csv_cell(category["created_by"]),
                    _csv_cell(category["created_at"]),
                    median_text,
                    patterns_median_text,
                ]
            )
        return out.getvalue()
