"""Typed-value checks for work-management actions."""

import unicodedata
from typing import TYPE_CHECKING

from .store_common import (
    StoreError,
)

if TYPE_CHECKING:
    pass


def _check_typed_control_chars(
    value: str | None, what: str, *, allow_newlines: bool = False
) -> None:
    """Refuse a typed send-back value carrying a control character.

    Read the value as typed, before the strip: whitespace-like
    control characters (VT, FF, NEL) would otherwise vanish silently
    and the clean spelling be stored, and an internal one would be
    stored invisibly in the note the labeler reads. Tab is allowed;
    line breaks are allowed in the note, not in a name.
    """
    allowed = "\t\r\n" if allow_newlines else "\t"
    for char in value or "":
        if char not in allowed and unicodedata.category(char) == "Cc":
            raise StoreError(
                f"{what} contains control character U+{ord(char):04X}; "
                "remove it and save again; nothing was sent back"
            )


def _typed_quality_bar_percent(percent: str | float | int | None) -> float:
    """Read the quality-bar percent as typed, refusing other spellings.

    Raw ``float()`` reads ``8_0`` and ``8e1`` as 80 and lets
    whitespace-like control characters around the digits vanish, so
    a bar the lead never wrote as a plain percent would be stored
    clean. Only plain digits with one optional decimal fraction
    (Arabic-Indic digits included), padded with spaces or tabs, are
    a typed percent; anything else is refused naming the typed
    value, and a control character is named by its U+XXXX code.
    """
    if isinstance(percent, bool) or percent is None:
        raise StoreError("quality bar must be a percent between 0 and 100")
    if isinstance(percent, (int, float)):
        return float(percent)
    for char in percent:
        if char != "\t" and unicodedata.category(char) == "Cc":
            raise StoreError(
                "quality bar percent contains control character "
                f"U+{ord(char):04X}; remove it and save again; "
                "nothing was saved"
            )
    text = percent.strip(" \t")
    whole, dot, fraction = text.partition(".")
    digits = "0123456789\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    if (
        not whole
        or any(char not in digits for char in whole)
        or (dot and (not fraction or any(char not in digits for char in fraction)))
    ):
        raise StoreError(
            f"quality bar percent {percent!r} is not a plain percent; "
            "write it as digits with an optional decimal fraction; "
            "nothing was saved"
        )
    return float(text)
