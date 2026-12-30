"""Median measures beside the shift handover register.

Moved out of ``handover`` unchanged and re-exported there, so
the screen, printed sheet and CSV keep reading the same
medians from the same recorded handovers.
"""

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from ..store_handover import HandoverRow


def median_done_percent(handovers: list[HandoverRow]) -> str | None:
    """Median done share across standing handovers, each handover
    weighing equally: the middle value of the ordered done shares
    (mean of the two middle values for an even count), after the
    NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location. Withdrawn handovers and handovers with
    no standing items (done percent undefined) stay outside;
    undefined when none remain, never 0. No done-share target is
    sourced, so none is applied. Exact fractions, shown to two
    decimals half-up like each handover's own done percent."""
    shares = sorted(
        Fraction(h["done_count"] * 100, h["open_count"] + h["done_count"])
        for h in handovers
        if not h["withdrawn_at"] and h["open_count"] + h["done_count"] > 0
    )
    if not shares:
        return None
    middle = len(shares) // 2
    median = (
        shares[middle] if len(shares) % 2 else (shares[middle - 1] + shares[middle]) / 2
    )
    value = (Decimal(median.numerator) / Decimal(median.denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return format(value, "f")


def median_items_per_handover(handovers: list[HandoverRow]) -> str | None:
    """Median standing items per standing handover, each standing
    handover weighing equally: the middle value of the ordered
    open-plus-done counts (mean of the two middle values for an
    even count), after the NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location. A standing handover
    with no items counts at a true 0; withdrawn handovers stay
    outside; undefined when no standing handover remains, never
    0. No typical item count is sourced, so none is applied.
    Exact fractions, shown to two decimals."""
    counts = sorted(
        h["open_count"] + h["done_count"] for h in handovers if not h["withdrawn_at"]
    )
    if not counts:
        return None
    middle = len(counts) // 2
    median = (
        Fraction(counts[middle])
        if len(counts) % 2
        else Fraction(counts[middle - 1] + counts[middle], 2)
    )
    value = (Decimal(median.numerator) / Decimal(median.denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return format(value, "f")


def median_handovers_per_creator(handovers: list[HandoverRow]) -> str | None:
    """Median standing handovers per named creator, each named
    creator weighing equally: the middle value of the ordered
    per-creator counts (mean of the two middle values for an even
    count), after the NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location. Withdrawn handovers
    stay outside, a handover with no named creator stays outside
    without an invented creator, and a creator with no standing
    handover is not invented as a zero; undefined when no named
    creator remains, never 0. No typical handover count per
    creator is sourced, so none is applied. Exact fractions,
    shown to two decimals."""
    per_creator: dict[str, int] = {}
    for handover in handovers:
        if handover["withdrawn_at"]:
            continue
        creator = handover["created_by"].strip()
        if creator:
            per_creator[creator] = per_creator.get(creator, 0) + 1
    if not per_creator:
        return None
    counts = sorted(per_creator.values())
    middle = len(counts) // 2
    median = (
        Fraction(counts[middle])
        if len(counts) % 2
        else Fraction(counts[middle - 1] + counts[middle], 2)
    )
    value = (Decimal(median.numerator) / Decimal(median.denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return format(value, "f")
