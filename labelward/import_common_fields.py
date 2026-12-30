"""The one field rule and date reading for imported fields."""

import datetime
import re
from collections.abc import Iterable, Mapping
from typing import Any, TypeVar

from .import_common_reading import _is_number, control_char, id_control_char
from .import_common_types import FieldFault

# ------------------------------------------------------------ field rule
#
# One rule for reading every imported field, whichever format
# carries it: absent and null stay absent; a present value must be
# the type the format writes; blank text and control characters
# are refused; a clean value the batch does not store is set aside
# in one named warning. field_fault names why a present value is
# refused (None when absent, null, or clean); each parser keeps
# its own error wording for the field it was reading.


_T = TypeVar("_T")


def required(value: _T | None, what: str) -> _T:
    """The value a producer promised, or a refusal naming it.

    Narrowing sites use this instead of ``assert value is not
    None``: an assert vanishes under ``python -O``, while this
    raises the same named error in every run mode.
    """
    if value is None:
        raise ValueError(f"{what} is missing; refusing to continue without it")
    return value


def required_mapping(value: object, what: str) -> Mapping[Any, Any]:
    """The mapping a producer promised, or a refusal naming it."""
    if not isinstance(value, Mapping):
        raise ValueError(f"{what} is not a mapping; refusing to read it as one")
    return value


def _fault(
    reason: str,
    char: str | None = None,
    index: int | None = None,
    entry: object = None,
) -> FieldFault:
    return {"reason": reason, "char": char, "index": index, "entry": entry}


def field_fault(
    value: object,
    kind: str,
    *,
    blank_ok: bool = False,
    newlines: bool = False,
    nul: bool = False,
    check_control: bool = True,
    minimum: float | None = None,
    exclusive_minimum: bool = False,
    choices: tuple[int, ...] | None = None,
) -> FieldFault | None:
    """Read one present field value by the shared rule.

    Kinds: "text" (non-blank text without control characters),
    "id" (whole number or such text), "number" (finite JSON
    number), "whole" (JSON integer), "boolean" (JSON true/false;
    null is present here, never absent), "entries" (list of
    objects; first bad entry only, see entry_faults for all).
    minimum bounds number/whole; choices bounds whole.
    """
    if kind == "boolean":
        return None if isinstance(value, bool) else _fault("not_boolean")
    if value is None:
        return None
    if kind == "text":
        if not isinstance(value, str):
            return _fault("not_text")
        if check_control:
            control = control_char(value, newlines=newlines, nul=nul)
            if control is not None:
                return _fault("control", char=control)
        if not blank_ok and not value.strip(" \t"):
            return _fault("blank")
        return None
    if kind == "id":
        if isinstance(value, str):
            return field_fault(value, "text", newlines=newlines)
        if isinstance(value, bool) or not isinstance(value, int):
            return _fault("not_id")
        return None
    if kind == "number":
        if not _is_number(value) or not isinstance(value, (int, float)):
            return _fault("not_number")
        if minimum is not None and (
            value < minimum or (exclusive_minimum and value == minimum)
        ):
            return _fault("below")
        return None
    if kind == "whole":
        if isinstance(value, bool) or not isinstance(value, int):
            return _fault("not_whole")
        if choices is not None and value not in choices:
            return _fault("not_whole")
        if minimum is not None and value < minimum:
            return _fault("below")
        return None
    if kind == "entries":
        faults = entry_faults(value)
        return faults[0] if faults else None
    raise ValueError(f"unknown field kind {kind!r}")


def entry_faults(value: object) -> list[FieldFault]:
    """Every way a set-aside list (predictions, drafts, licenses)
    is not a list of objects; empty when absent, null, or clean."""
    if value is None:
        return []
    if not isinstance(value, list):
        return [_fault("not_list")]
    return [
        _fault("entry_not_object", index=index, entry=entry)
        for index, entry in enumerate(value, start=1)
        if not isinstance(entry, dict)
    ]


def nested_control_fault(path: str, value: object) -> tuple[str, str, bool] | None:
    """First control character in copied metadata, with its path.

    Metadata keeps its JSON shape, so field names and string
    values nested in lists/objects are read as written too;
    tab/CR/LF are legitimate written text. Returns (path, char,
    is_field_name) or None.
    """
    if isinstance(value, str):
        control = control_char(value, newlines=True)
        if control is not None:
            return path, control, False
        return None
    if isinstance(value, dict):
        for key, nested in value.items():
            control = control_char(key, newlines=True)
            if control is not None:
                return path, control, True
            fault = nested_control_fault(f"{path}.{key}" if path else key, nested)
            if fault is not None:
                return fault
        return None
    if isinstance(value, list):
        for index, nested in enumerate(value, start=1):
            fault = nested_control_fault(f"{path}[{index}]", nested)
            if fault is not None:
                return fault
    return None


def metadata_fault(path: str, value: object, noun: str = "metadata") -> str | None:
    """Name a control character in copied metadata, if any."""
    fault = nested_control_fault(path, value)
    if fault is None:
        return None
    found_path, control, is_name = fault
    if is_name:
        label = f"{noun} field name" if noun else "field name"
    else:
        label = f"{noun} {found_path}" if noun else found_path
    return f"{label} contains control character U+{ord(control):04X}"


def extra_fields_fault(
    record: Mapping[str, object], known: Iterable[str]
) -> tuple[tuple[str, str, bool] | None, bool]:
    """Read fields beyond the ones the batch stores, as written.

    Returns (fault, has_extra): a control character in an extra
    field name or string value, nested included, refuses the
    record; clean non-null extras are set aside and counted by
    the caller in one summary warning. Absent and null extras
    stay quiet.
    """
    known_set = set(known)
    extras = {field: value for field, value in record.items() if field not in known_set}
    fault = nested_control_fault("", extras)
    has_extra = any(value is not None for value in extras.values())
    return fault, has_extra


# --------------------------------------------------------------------- dates

_ISO_DATE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"(?:[ T](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?Z?)?$"
)
_SLASH_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def read_date(value: object, date_order: str = "unambiguous") -> tuple[str, str]:
    """Return (iso_date, how_it_was_read) or raise ValueError with reason.

    The date is read as written: a control character (except tab)
    refuses it naming its U+XXXX code, instead of being stripped
    to the clean date; space/tab padding still reads.
    """
    control = id_control_char(value)
    if control is not None:
        raise ValueError(
            f"date {value!r} contains control character "
            f"U+{ord(control):04X}; remove it in the source file"
        )
    text = str(value).strip(" \t")
    match = _ISO_DATE.match(text)
    if match:
        year, month, day = (int(g) for g in match.groups()[:3])
        try:
            iso = datetime.date(year, month, day).isoformat()
        except ValueError:
            raise ValueError(f"date {value!r} is not a real calendar date") from None
        hour, minute, second = match.groups()[3:]
        if hour is not None:
            # The written time is read as written too: 99:99:99
            # beside a real date is not a moment that happened,
            # so its date must not be stored as if it read cleanly.
            try:
                datetime.time(int(hour), int(minute), int(second or 0))
            except ValueError:
                raise ValueError(
                    f"date {value!r} carries a time that is not a time of day"
                ) from None
        how = "YYYY-MM-DD HH:MM:SS" if len(text) > 10 else "YYYY-MM-DD"
        return iso, how
    match = _SLASH_DATE.match(text)
    if match:
        first, second, year = (int(g) for g in match.groups())
        if date_order == "day_first":
            day, month, how = first, second, "DD/MM/YYYY (chosen at import)"
        elif date_order == "month_first":
            month, day, how = first, second, "MM/DD/YYYY (chosen at import)"
        elif first > 12 and second <= 12:
            day, month, how = first, second, "DD/MM/YYYY"
        elif second > 12 and first <= 12:
            month, day, how = first, second, "MM/DD/YYYY"
        elif first > 12 and second > 12:
            raise ValueError(f"date {value!r} is not a real calendar date")
        else:
            raise ValueError(
                f"date {value!r} could be day-first or month-first; "
                "choose the date order at import instead of guessing"
            )
        try:
            return datetime.date(year, month, day).isoformat(), how
        except ValueError:
            raise ValueError(f"date {value!r} is not a real calendar date") from None
    raise ValueError(
        f"date {value!r} is not YYYY-MM-DD or a slash date with a 4-digit year"
    )
