"""The one exact decimal writing every page shares.

A Fraction only gained ``__format__`` with a decimal spec in
Python 3.12, so ``f"{fraction:.2f}"`` crashed the page on 3.10
and 3.11. Writing the number through ``float`` instead loses
the exact value for large counts. This module writes a
Fraction, a Decimal, or an int with a fixed number of decimal
places using integer arithmetic only: the scaled numerator is
divided by the denominator and the remainder decides the last
digit, so the printed number is the exact value rounded once,
on every supported Python.
"""

from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from fractions import Fraction

__all__ = ["exact_decimal", "exact_decimal_text"]


def _scaled(value: Fraction | Decimal | int, places: int, rounding: str) -> int:
    """The value times 10**places, rounded to an integer exactly."""
    if places < 0:
        raise ValueError("places must not be negative")
    if rounding not in (ROUND_HALF_EVEN, ROUND_HALF_UP):
        raise ValueError(f"unsupported rounding {rounding!r}")
    exact: Fraction = value if isinstance(value, Fraction) else Fraction(value)
    scaled: int = exact.numerator * 10**places
    quotient, remainder = divmod(abs(scaled), exact.denominator)
    twice = remainder * 2
    if twice > exact.denominator or (
        twice == exact.denominator and (rounding == ROUND_HALF_UP or quotient % 2 == 1)
    ):
        quotient += 1
    return -quotient if scaled < 0 else quotient


def exact_decimal(
    value: Fraction | Decimal | int,
    places: int = 2,
    *,
    rounding: str = ROUND_HALF_EVEN,
) -> Decimal:
    """The exact value as a Decimal with ``places`` decimal places."""
    scaled = _scaled(value, places, rounding)
    sign = 1 if scaled < 0 or (scaled == 0 and _is_negative_zero(value)) else 0
    digits = tuple(int(digit) for digit in str(abs(scaled)))
    return Decimal((sign, digits, -places))


def _is_negative_zero(value: Fraction | Decimal | int) -> bool:
    return isinstance(value, Decimal) and value.is_zero() and value.is_signed()


def exact_decimal_text(
    value: Fraction | Decimal | int,
    places: int = 2,
    *,
    signed: bool = False,
    rounding: str = ROUND_HALF_EVEN,
) -> str:
    """The exact value written with ``places`` decimal places.

    ``signed`` writes a leading ``+`` for zero and positive
    values, matching the ``+.2f`` spec the pages used before.
    A negative value that rounds to zero keeps its minus sign,
    also matching the format spec.
    """
    scaled = _scaled(value, places, rounding)
    negative = scaled < 0 or (
        scaled == 0
        and (
            _is_negative_zero(value)
            or (isinstance(value, Fraction) and value < 0)
            or (isinstance(value, Decimal) and value < 0)
        )
    )
    digits = str(abs(scaled)).rjust(places + 1, "0")
    if places:
        digits = digits[:-places] + "." + digits[-places:]
    if negative:
        return "-" + digits
    return ("+" if signed else "") + digits
