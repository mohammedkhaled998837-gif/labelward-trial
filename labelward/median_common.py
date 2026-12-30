"""The one median-of-counts definition every register shares.

Each named actor (or batch) is weighted equally; the median is
the middle count, or the mean of the two middle counts for an
even number of names (NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location). A row with no recorded
name, or a blank one, stays outside the median rather than
being invented as a named actor, and a name with no recorded
row is not invented as a zero; with no named actor at all the
median is undefined, never 0. No typical count is imposed.
Each register keeps its own wording for what is counted; only
the arithmetic lives here.
"""

from collections import Counter
from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction

from .number_text import exact_decimal_text


def median_of_fractions(values: Iterable[Fraction]) -> Fraction | None:
    """Middle value, or mean of the two middle values."""
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def median_of_counts(counts: Iterable[int]) -> Fraction | None:
    """Middle count, or mean of the two middle counts."""
    return median_of_fractions(Fraction(count) for count in counts)


def median_decimal_counts(counts: Iterable[int]) -> Decimal | None:
    """Median count as Decimal, for pages that print it that way."""
    median = median_of_counts(counts)
    if median is None:
        return None
    # A count median has denominator 1 or 2, so this is exact
    # integer arithmetic, never a rounded division.
    if median.denominator == 1:
        return Decimal(median.numerator)
    return Decimal(median.numerator * 5).scaleb(-1)


def median_per_name(
    names: Iterable[str | None], *, strip_names: bool
) -> Fraction | None:
    """Median row count per named actor or batch.

    ``strip_names`` keeps each register's recorded behaviour:
    registers that counted the actor as written pass False, so
    a name with surrounding spaces stays its own actor, while
    registers that stripped pass True and those spellings merge.
    Blank and unrecorded names stay outside either way.
    """
    counted = Counter(
        name.strip() if strip_names else name for name in names if name and name.strip()
    )
    return median_of_counts(counted.values())


def median_count_text(median: Fraction | None) -> str:
    """Two-decimal median count, or undefined when there is none."""
    return "undefined" if median is None else exact_decimal_text(median)
