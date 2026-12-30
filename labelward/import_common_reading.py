"""Identity, decoding, and JSON reading shared by import parsers."""

import json
import math
import unicodedata
from collections.abc import Iterable

from .import_common_types import ImportResult


def canonical_name(value: object) -> str:
    text = unicodedata.normalize("NFC", str(value or ""))
    visible = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return " ".join(visible.split())


def identity_key(value: object) -> str:
    return canonical_name(value).casefold()


def control_char(
    value: str, *, newlines: bool = False, nul: bool = False
) -> str | None:
    """First control character in written text, or None.

    Tab is always allowed (it canonicalises to a space or is
    written text); CR/LF are allowed only where the field quotes
    written text (span text, metadata notes), and NUL only where
    it already draws its own warning and is stored exactly.
    """
    allowed = "\t" + ("\r\n" if newlines else "") + ("\x00" if nul else "")
    return next(
        (
            char
            for char in value
            if char not in allowed and unicodedata.category(char) == "Cc"
        ),
        None,
    )


def id_control_char(value: object) -> str | None:
    """First control character (except tab) in a written id, or None.

    Read the id as written, before canonicalisation: a whitespace
    control character (VT, FF, NEL) around it would otherwise vanish
    and the clean id import silently, and an internal one would be
    stored invisibly in external_id. Tab is allowed; it
    canonicalises to a space.
    """
    if not isinstance(value, str):
        return None
    return control_char(value)


def _id_text(value: object) -> str | None:
    """Task/image/category id as stored text, or None if unusable.

    An id is a string or a whole number (Label Studio and COCO write
    numbers, other exports write strings; 539 and "539" are one
    task). A boolean, a float, a list, or an object is refused by
    the caller naming the value: str()-coercing true to 'True' made
    it collide with the string id "True", 532.0 and 532 split into
    two tasks, and [532] was stored as '[532]' — spellings the file
    never wrote, splitting or merging tasks unnamed. A string id
    carrying a control character is refused the same way, naming
    its U+XXXX code via id_control_char.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and canonical_name(value):
        if id_control_char(value) is not None:
            return None
        return canonical_name(value)
    return None


def _resolve_label(label: object, label_set: Iterable[str] | None) -> str | None:
    """Stored spelling for a label, or None if it is not in the set.

    A look-alike spelling (case, format characters, whitespace, NFD) resolves to the
    label as written in the set, so answers never split by spelling.
    """
    key = identity_key(label)
    for existing in label_set or []:
        if identity_key(existing) == key:
            return canonical_name(existing)
    return None


def _label_list(
    where: str, field: str, raw: object, errors: list[str]
) -> tuple[list[str], int]:
    """Label entries from a result value, type-checked.

    The value must be a list of label strings: a bare string would
    iterate by character, and a boolean/number entry str()-coerced
    to 'True'/'539' could match a label the file never chose.
    Non-string entries are named in errors and dropped here; the
    record is rejected on those errors, never imported in part.
    """
    if raw is None:
        return [], 0
    if not isinstance(raw, list):
        errors.append(f"{where}: {field} {raw!r} is not a list of labels")
        return [], 1
    labels: list[str] = []
    for entry in raw:
        if isinstance(entry, str):
            labels.append(entry)
        else:
            errors.append(f"{where}: {field} entry {entry!r} is not a label string")
    return labels, len(raw)


def decode_content(raw: bytes, encoding: str) -> str:
    """Decode an uploaded file strictly, in the encoding the lead chose.

    Excel on Windows saves Arabic CSV as Windows-1256 unless told
    otherwise. Decoding is always strict: a file that is not valid in the
    chosen encoding is rejected with a clear message, never read with
    characters dropped or replaced.
    """
    if encoding not in ("utf-8", "windows-1256"):
        raise ValueError(
            "choose the file encoding: UTF-8 or Windows-1256 "
            "(Excel on Windows saves Arabic CSV as Windows-1256)"
        )
    codec = "utf-8-sig" if encoding == "utf-8" else "cp1256"
    try:
        return raw.decode(codec, errors="strict")
    except UnicodeDecodeError as exc:
        other = "Windows-1256" if encoding == "utf-8" else "UTF-8"
        chosen = "UTF-8" if encoding == "utf-8" else "Windows-1256"
        raise ValueError(
            f"file is not valid {chosen} (byte {exc.start}: {exc.reason}); "
            f"nothing was imported and no character was dropped. If the "
            f"file came from Excel on Windows it may be {other} — choose "
            f"{other} and import again"
        ) from exc


def _result() -> ImportResult:
    return {
        "items": [],
        "errors": [],
        "warnings": [],
        "delimiter": None,
        "records_read": 0,
        "records_rejected": 0,
        "annotations_read": 0,
        "annotations_imported": 0,
        "annotations_rejected": 0,
        "annotations_cancelled": 0,
        "labels_from_file": None,
    }


def _loads_no_duplicate_keys(content: str) -> object:
    """json.loads that refuses a repeated key in any object.

    Plain json.loads lets the last value silently win, the same
    silent loss as a duplicated CSV header column: what the file
    said first disappears unnamed. A repeated key is an error
    naming the key; nothing is imported from such a file.
    """

    def no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        obj: dict[str, object] = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(
                    f"duplicate key {key!r} in a JSON object; the "
                    "second value would silently replace the first"
                )
            obj[key] = value
        return obj

    data: object = json.loads(content, object_pairs_hook=no_duplicates)
    return data


def _load_json_import(content: str) -> tuple[ImportResult, object]:
    """(result, data) for a JSON import file; data None on refusal.

    Empty, malformed, and duplicate-key files are refused by name
    with nothing imported, the same wording for every JSON format.
    """
    out = _result()
    if not content.strip():
        out["errors"].append("file is empty; nothing was read")
        return out, None
    try:
        return out, _loads_no_duplicate_keys(content)
    except json.JSONDecodeError as exc:
        out["errors"].append(
            f"line {exc.lineno}, column {exc.colno}: not valid JSON "
            f"({exc.msg}); nothing was imported"
        )
    except ValueError as exc:
        out["errors"].append(f"{exc}; nothing was imported")
    return out, None


def _is_number(value: object) -> bool:
    # NaN/Infinity (JSON allows the literals, 1e999 overflows to inf)
    # pass every comparison as False, so bounds checks alone accept
    # them; a delivered file then contains literal NaN, invalid JSON.
    # A huge written integer (10**400) is past every finite float
    # these fields store, and math.isfinite raises OverflowError on
    # it instead of answering, so it refuses by name like 1e999.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False
