"""SQLite storage and the labeling-quality domain rules.

Final-label provenance is explicit: a task's final label is *agreed*
(two or more labelers, all assignments finished, same answer),
*adjudicated* (the QA lead picked it and wrote why), or
*accepted single* (one labeler, and the lead explicitly accepted it as
single-labeled). Anything else has no final label and says why: awaiting
labels, disagreement not yet adjudicated, single label not accepted, or
rework still open. Original answers are never overwritten; resubmission
after rework archives the previous answer.
"""

import datetime
import functools
import io
import re
import sqlite3
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Literal, ParamSpec, Protocol, TypedDict, TypeVar, cast

from .csv_writer import csv_writer
from .import_common import (
    IMPORT_REPORT_CSV_HEADER as IMPORT_REPORT_CSV_HEADER,
)
from .import_common import _csv_cell as _csv_cell
from .import_common import (
    import_report_csv_cells as import_report_csv_cells,
)


class _AnnotationBase(TypedDict):
    label: str


class Annotation(_AnnotationBase, total=False):
    """One stored answer/final: a label, plus its box set if any."""

    bbox: list[float] | None
    coord: str | None


# Raw agreement, Cohen's kappa and Krippendorff's alpha are measures
# over nominal labels. For box (detection) work no box-match rule is
# claimed (docs/sources.md), so the measures are not computed there;
# the screen and the quality report say exactly that, with the true
# double-labeled count, instead of reading "0 label pairs compared"
# as "0 tasks finished by both".
DETECTION_AGREEMENT_NOTE = (
    "Raw agreement, Cohen's kappa and Krippendorff's alpha are "
    "nominal-label measures and are not computed for box (detection) "
    "batches; no box-match rule is claimed."
)

# Same treatment for per-labeler match against the final: it is a
# label comparison, so for box work it is not computed and must not
# be worded as "no finals yet" once final box sets exist.
DETECTION_FINAL_MATCH_NOTE = (
    "profile match against final box sets is not computed for box "
    "(detection) batches; no box-match rule is claimed"
)


def annotations_text(annotations: Iterable[Annotation] | None) -> str:
    """Name an answer/final as it is: a label, or its box set."""
    if not annotations:
        return "not recorded"
    return "; ".join(
        f"{ann['label']} {ann['bbox']} {ann.get('coord') or ''}".strip()
        if ann.get("bbox")
        else ann["label"]
        for ann in annotations
    )


MAX_NAME_CHARS = 300


def canonical_name(value: object) -> str:
    """NFC, format characters removed, whitespace runs collapsed.

    Names/labels that look identical on screen are stored as the
    same text; every Unicode Cf character is removed, not only the
    familiar zero-width ones.
    """
    text = unicodedata.normalize("NFC", str(value or ""))
    visible = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return " ".join(visible.split())


def identity_key(value: object) -> str:
    """Identity of a labeler/label/batch name: canonical and
    case-insensitive, so 'Ana', 'ana' and 'Ana<WORD JOINER>' are one."""
    return canonical_name(value).casefold()


def check_name_length(value: str, what: str) -> None:
    if len(value) > MAX_NAME_CHARS:
        raise StoreError(
            f"{what} is {len(value)} characters; the limit is "
            f"{MAX_NAME_CHARS}; shorten it; nothing was saved"
        )


def required_name(value: str, what: str) -> str:
    text = canonical_name(value or "")
    if not text:
        raise StoreError(f"{what} is required; nothing was saved")
    check_name_length(text, what)
    return text


def check_no_control_chars(
    value: str, what: str, *, allow_newlines: bool = False
) -> None:
    """Refuse a typed value carrying a control character, by name.

    Read the value as typed, before canonicalisation: whitespace-like
    control characters (VT, FF, NEL) would otherwise vanish silently
    and the clean spelling be stored, and an internal one would be
    stored invisibly. Tab is allowed; it canonicalises to a space.
    Long text also allows line breaks (CR, LF) when allow_newlines.
    """
    allowed = "\t\r\n" if allow_newlines else "\t"
    for char in value:
        if char not in allowed and unicodedata.category(char) == "Cc":
            raise StoreError(
                f"{what} contains control character U+{ord(char):04X}; "
                "remove it and save again; nothing was saved"
            )


def typed_percent(value: float | str | None, what: str) -> float:
    """Read a percent as typed: plain digits, optional fraction.

    ``float()`` also reads spellings nobody typed as a percent —
    ``8_0``, ``8e1``, ``+80``, and whitespace control characters
    around the digits — and would store the clean number silently.
    Those are refused by name with the typed value; Arabic-Indic
    digits and space/tab padding are the same percent as typed.
    """
    if isinstance(value, bool) or value is None:
        raise StoreError(f"{what} must be a number; nothing was saved")
    if isinstance(value, (int, float)):
        return float(value)
    check_no_control_chars(value, what)
    if not re.fullmatch(r"[ \t]*(?:\d+(?:\.\d*)?|\.\d+)[ \t]*", value):
        raise StoreError(
            f"{what} must be a plain percent, got {value!r}; nothing was saved"
        )
    return float(value.strip(" \t"))


def typed_id(value: str, what: str) -> int:
    """Read a record id as typed: plain whole digits only.

    ``int()`` also reads spellings nobody chose — ``1_0`` as id 10,
    ``+1``, and whitespace control characters around the digits —
    and would act on that record silently. Those are refused by
    name with the typed value; Arabic-Indic digits and space/tab
    padding are the same id as typed.
    """
    check_no_control_chars(value, what)
    if not re.fullmatch(r"[ \t]*\d+[ \t]*", value):
        raise StoreError(f"{what} must be a number, got {value!r}; nothing was saved")
    digits = value.strip(" \t")
    # Leading zeros in any decimal script are padding, not size:
    # 5000 zeros then 1 is the id 1. Only significant digits count
    # toward the limit, and a huge refusal names the digit count
    # instead of echoing thousands of digits back.
    start = 0
    while start < len(digits) and unicodedata.decimal(digits[start]) == 0:
        start += 1
    significant = digits[start:]
    if len(significant) > 18:
        raise StoreError(
            f"{what} has {len(significant)} significant digits, too "
            "large for a record id; nothing was saved"
        )
    return int(significant or "0")


MAX_REWORK_REASON = 50000


def check_reason_length(value: str, what: str) -> None:
    if len(value) > MAX_REWORK_REASON:
        raise StoreError(
            f"Not saved: the {what} is {len(value)} characters; "
            f"the limit is {MAX_REWORK_REASON}; shorten it and save "
            "again; nothing was saved."
        )


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


WithdrawnTable = Literal[
    "guideline_version_acks",
    "guideline_versions",
    "review_sla_entries",
    "review_sla_targets",
]


def set_withdrawn(
    db: sqlite3.Connection,
    table: WithdrawnTable,
    row_id: int,
    *,
    withdraw: bool,
    reason: str,
    actor: str,
) -> None:
    """Mark one register row withdrawn, or standing again on restore.

    The table is a closed literal list, never caller text. History and
    commit stay with each register, which names its own old/new values.
    """
    if withdraw:
        db.execute(
            f"UPDATE {table} SET withdrawn_at = ?, "
            "withdrawn_by = ?, withdraw_reason = ? WHERE id = ?",
            (now_iso(), actor, reason, row_id),
        )
    else:
        db.execute(
            f"UPDATE {table} SET withdrawn_at = NULL, "
            "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
            (row_id,),
        )


def today() -> datetime.date:
    """Today where the lead sits: the one place the program asks.

    Everything that "happened today" -- a blank recorded date, the
    future-date refusal in actual_date, a return recorded today --
    asks this function, so the day has one definition. There is no
    environment variable or setting that moves it; only the tests
    pin it, by mock, inside the tests.
    """
    return datetime.datetime.now(datetime.timezone.utc).astimezone().date()


def entry_date(
    moment: datetime.datetime | None = None,
    tz: datetime.tzinfo | None = None,
) -> str:
    """The lead's entry date: today in the user's own timezone.

    A blank recorded date means today where the lead sits, not the
    UTC date, which is still yesterday in the first hours after
    local midnight and would land the work in the wrong month.
    """
    if moment is None and tz is None:
        return today().isoformat()
    base = moment or datetime.datetime.now(datetime.timezone.utc)
    return base.astimezone(tz).date().isoformat()


def recorded_date(value: object, field: str = "recorded date") -> str | None:
    """Lead-entered business date (YYYY-MM-DD) or None.

    Blank means the entry date, and the screen says so beside the
    field; a written date must be a real YYYY-MM-DD date or the
    whole action is refused with nothing changed.
    """
    if isinstance(value, str):
        # Read as typed: a control character around the date, or a
        # control-only value reading as blank, is refused naming
        # the field and code, never trimmed to the clean date or
        # silently taken as the entry date.
        check_no_control_chars(value, field)
    shown: object = value.strip(" \t") if isinstance(value, str) else value
    if not shown:
        return None
    # Strict YYYY-MM-DD only: the basic (20440719) and week-date
    # (2044-W29-4) ISO forms that date.fromisoformat also reads are
    # refused by name, because the screen promises YYYY-MM-DD and a
    # silently normalized form is not what was written.
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return value.isoformat()
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
    ):
        raise StoreError(
            f"{field} must be a real date as YYYY-MM-DD, got "
            f"{value!r}; nothing was changed"
        )
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except ValueError:
        raise StoreError(
            f"{field} must be a real date as YYYY-MM-DD, got "
            f"{shown!r}; nothing was changed"
        ) from None


def joined_text(joined_date: str | None) -> str:
    """The joined date as written, or that none was recorded.

    A blank joined date stays unknown: the day the record was
    created is not the day the person joined, so it is never
    shown in its place. Renderings prefix this with "joined",
    giving "joined date not recorded" when nothing was written.
    """
    return joined_date or "date not recorded"


def actual_date(value: object, field: str = "recorded date") -> str | None:
    """Lead-entered date for something that already happened.

    Same strict reading as recorded_date, plus a written date after
    the entry date is refused by name: a payment cannot already
    have been made tomorrow. Business dates that may legitimately
    be future-dated (a delivery recorded for its month, a due or
    effective date, a wage period) keep using recorded_date.
    """
    written = recorded_date(value, field)
    if written is not None and written > entry_date():
        raise StoreError(
            f"{field} {written} is in the future, so it cannot "
            "already have happened; enter the date it happened, "
            "today or earlier; nothing was saved"
        )
    return written


MAX_REASON_CHARS = 50000


def check_text_length(
    value: str | None, what: str, limit: int = MAX_REASON_CHARS
) -> None:
    """Cap a written reason/note like the adjudication reason.

    The refusal names the actual length and the limit, and nothing
    is saved; a text at exactly the limit is stored whole.
    """
    if value and len(value) > limit:
        raise StoreError(
            f"{what} is {len(value)} characters; the limit is "
            f"{limit}; shorten it; nothing was saved"
        )


def csv_text(
    header: Sequence[object],
    rows: Iterable[Sequence[object]],
    *,
    lineterminator: str = "\r\n",
) -> str:
    """One CSV download: the header row, then each row as given."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator=lineterminator)
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


class StoreError(ValueError):
    pass


def refuse_left_work(
    db: sqlite3.Connection,
    person: str,
    state: str,
    work_date: str | None,
    new_work: str,
    dated_work: str,
) -> None:
    """New work cannot wait on a registered labeler who left.

    A pending item naming a labeler recorded as left would wait on
    someone who no longer works here, and work dated after she left
    cannot have happened. Work dated on or before the left date is
    history and still records, and an unregistered person is not
    refused. ``new_work`` and ``dated_work`` are the caller's own
    words for the work, as in "new review work" and "a review".
    """
    for row in db.execute("SELECT name, status, left_date, left_reason FROM labelers"):
        if identity_key(str(row["name"])) != identity_key(person):
            continue
        if row["status"] != "left":
            return
        left_date = str(row["left_date"] or "")
        if state == "pending":
            raise StoreError(
                f"{row['name']} is recorded as left "
                f"({left_date}: {row['left_reason']}) and takes no "
                f"{new_work}; reactivate the labeler "
                "first if that record is wrong; nothing was saved"
            )
        if work_date is not None and left_date and work_date > left_date:
            raise StoreError(
                f"{row['name']} is recorded as left on {left_date} "
                f"({row['left_reason']}), so {dated_work} "
                f"dated {work_date} cannot have happened; "
                "nothing was saved"
            )
        return


_P = ParamSpec("_P")
_R = TypeVar("_R")


class AtomicStore(Protocol):
    def atomic(self, what: str) -> AbstractContextManager[None]: ...


def atomic_press(
    what: str,
) -> Callable[[Callable[_P, _R]], Callable[_P, _R]]:
    """Run the whole method inside Store.atomic(what).

    For money and final-decision presses whose checks read state
    before writing: the read, the check, and the write are one
    BEGIN IMMEDIATE transaction, so a second connection cannot
    slip between them. Inner ``with self.db`` blocks must become
    ``with self.atomic(...)`` so they join instead of committing.
    """

    def decorate(fn: Callable[_P, _R]) -> Callable[_P, _R]:
        @functools.wraps(fn)
        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            store = cast("AtomicStore", args[0])
            with store.atomic(what):
                return fn(*args, **kwargs)

        return wrapper

    return decorate


def _agreement_summary(agreement: Mapping[str, object]) -> dict[str, object]:
    """Agreement numbers without the per-task state payload."""
    return {
        key: agreement[key]
        for key in (
            "task_type",
            "double_finished",
            "raw_agreed",
            "raw_compared",
            "raw_agreement",
            "pairwise",
            "alpha",
            "coincidence",
            "exact_box_set_compared",
            "exact_box_set_matched",
            "span_agreement",
        )
    }


def _coincidence(
    units: Iterable[Iterable[str | None]],
) -> dict[str, dict[str, float]]:
    matrix: dict[str, dict[str, float]] = {}
    for unit in units:
        values = [v for v in unit if v is not None]
        if len(values) < 2:
            continue
        weight = 1.0 / (len(values) - 1)
        for i, c in enumerate(values):
            for j, k in enumerate(values):
                if i != j:
                    row = matrix.setdefault(c, {})
                    row[k] = row.get(k, 0.0) + weight
    return matrix


def _alpha_from_coincidence(
    matrix: Mapping[str, Mapping[str, float]],
) -> float | None:
    totals = {c: sum(row.values()) for c, row in matrix.items()}
    n = sum(totals.values())
    if not n:
        return None
    do = sum(v for c, row in matrix.items() for k, v in row.items() if c != k) / n
    de = (
        (
            sum(totals[c] * totals[k] for c in totals for k in totals if c != k)
            / (n * (n - 1))
        )
        if n > 1
        else 0
    )
    return None if not de else 1.0 - do / de


def with_original_answer(
    submission: dict[str, object], history: list[dict[str, object]]
) -> dict[str, object]:
    """Submission dict with its first (pre-rework) answer named.

    The original is the earliest history entry when the work was
    sent back and resubmitted, otherwise the submission itself.
    """
    submission["history"] = history
    first = history[0] if history else submission
    submission["original_label"] = first["label"]
    submission["original_annotations"] = first["annotations"]
    return submission


class KindDecisionRow(TypedDict):
    """One recorded decision: kind first, then its batch."""

    kind: str
    batch_name: str
    detail: str
    actor: str
    created_at: str


class BatchKindDecisionRow(TypedDict):
    """One recorded decision: batch first, then its kind."""

    batch_name: str
    kind: str
    detail: str
    actor: str
    created_at: str


class ActionDecisionRow(TypedDict):
    """One recorded decision named by its action word."""

    batch_name: str
    action: str
    detail: str
    actor: str
    created_at: str


class BatchDecisionRow(TypedDict):
    """One recorded decision of a single kind, batch named."""

    batch_name: str
    detail: str
    actor: str
    created_at: str


def _decision_event_rows(
    db: sqlite3.Connection, kinds: Sequence[str]
) -> list[sqlite3.Row]:
    """Recorded events of the given kinds with their batch name,
    newest first; a deleted batch joins to no name."""
    marks = ", ".join("?" for _ in kinds)
    return db.execute(
        "SELECT e.kind, b.name AS batch_name, e.detail, "
        "e.actor, e.created_at FROM events e "
        "LEFT JOIN batches b ON b.id = e.batch_id "
        f"WHERE e.kind IN ({marks}) "
        "ORDER BY e.id DESC",
        list(kinds),
    ).fetchall()


def kind_decision_events(
    db: sqlite3.Connection, kinds: Sequence[str]
) -> list[KindDecisionRow]:
    """Every recorded decision of the kinds, newest first."""
    return [
        {
            "kind": str(r["kind"]),
            "batch_name": str(r["batch_name"] or ""),
            "detail": str(r["detail"] or ""),
            "actor": str(r["actor"] or ""),
            "created_at": str(r["created_at"]),
        }
        for r in _decision_event_rows(db, kinds)
    ]


def batch_kind_decision_events(
    db: sqlite3.Connection, kinds: Sequence[str]
) -> list[BatchKindDecisionRow]:
    """Every recorded decision of the kinds, batch first."""
    return [
        {
            "batch_name": str(r["batch_name"] or ""),
            "kind": str(r["kind"]),
            "detail": str(r["detail"] or ""),
            "actor": str(r["actor"] or ""),
            "created_at": str(r["created_at"]),
        }
        for r in _decision_event_rows(db, kinds)
    ]


def action_decision_events(
    db: sqlite3.Connection,
    actions: Mapping[str, str],
    *,
    missing_batch: str = "",
) -> list[ActionDecisionRow]:
    """Every recorded decision, kind named by its action word; a
    batch that joins to no name reads as ``missing_batch``."""
    return [
        {
            "batch_name": str(r["batch_name"] or missing_batch),
            "action": actions[str(r["kind"])],
            "detail": str(r["detail"] or ""),
            "actor": str(r["actor"] or ""),
            "created_at": str(r["created_at"]),
        }
        for r in _decision_event_rows(db, list(actions))
    ]


def batch_decision_events(
    db: sqlite3.Connection, kinds: Sequence[str]
) -> list[BatchDecisionRow]:
    """Every recorded decision of the kinds, kind not repeated."""
    return [
        {
            "batch_name": str(r["batch_name"] or ""),
            "detail": str(r["detail"] or ""),
            "actor": str(r["actor"] or ""),
            "created_at": str(r["created_at"]),
        }
        for r in _decision_event_rows(db, kinds)
    ]
