"""CSV shapes shared by the registers.

The decision/event/assignment/delivery/correction/action registers write
their rows through the one copy of each shape here;
``register_common`` re-exports them for its importers.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, TypedDict, TypeVar

from ..store_common import _csv_cell, csv_text

if TYPE_CHECKING:
    from ..store_admin_types import EventRow
    from ..store_common import KindDecisionRow


def event_register_csv(
    events: Iterable[EventRow],
    header: Sequence[str],
    *,
    extra_column: tuple[str, str] | None = None,
) -> str:
    """One row per recorded event: kind, detail, actor, when.

    A register may add one extra column carrying the same value
    on every row; registers that pass none are unchanged.
    """
    full_header = list(header)
    if extra_column is not None:
        full_header.append(extra_column[0])
    rows = []
    for event in events:
        row: list[object] = [
            event["kind"],
            _csv_cell(event["detail"] or ""),
            _csv_cell(event["actor"] or "not recorded"),
            event["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        rows.append(row)
    return csv_text(full_header, rows)


def detail_actor_csv(
    events: Iterable[EventRow],
    actor_header: str,
    *,
    extra_column: tuple[str, str] | None = None,
) -> str:
    """One row per recorded event: detail, who acted, when.

    An unrecorded detail prints empty, while an unrecorded actor
    prints "not recorded"; the register names the actor column.
    A register may add one extra column carrying the same value
    on every row; registers that pass none are unchanged.
    """
    header = ["detail", actor_header, "when"]
    if extra_column is not None:
        header.append(extra_column[0])
    rows = []
    for event in events:
        row: list[object] = [
            _csv_cell(event["detail"] or ""),
            _csv_cell(event["actor"] or "not recorded"),
            event["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        rows.append(row)
    return csv_text(header, rows)


class DecisionEventRow(TypedDict):
    """The fields a decision-event CSV row reads."""

    kind: str
    detail: str | None
    actor: str | None
    created_at: str


def decision_event_csv(
    events: Iterable[DecisionEventRow],
    header: Sequence[str],
    decision_label: Callable[[str], str],
    *,
    extra_column: tuple[str, str] | None = None,
    actor_fallback: str = "not recorded",
) -> str:
    """One row per recorded decision event: the decision as the
    register names it, detail, who decided, and when.

    An unrecorded detail prints empty, while an unrecorded actor
    prints ``actor_fallback`` ("not recorded" unless the register
    has always printed it empty). ``decision_label`` is the
    register's own kind lookup, so a register that prints an
    unknown kind as-is and one that refuses it both keep their
    choice. A register may add one extra column carrying the same
    value on every row; registers that pass none are unchanged.
    """
    full_header = list(header)
    if extra_column is not None:
        full_header.append(extra_column[0])
    rows = []
    for event in events:
        row: list[object] = [
            decision_label(event["kind"]),
            _csv_cell(event["detail"] or ""),
            _csv_cell(event["actor"] or actor_fallback),
            event["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        rows.append(row)
    return csv_text(full_header, rows)


def decision_csv(
    entries: Iterable[Mapping[str, object]],
    *,
    kind_header: str | None = None,
    kind_labels: Mapping[str, str] | None = None,
    batch_not_recorded: bool = False,
    detail_not_recorded: bool = False,
    extra_column: tuple[str, str] | None = None,
    extra_columns: Sequence[tuple[str, str]] = (),
) -> str:
    """One row per recorded decision: batch, the decision itself
    when the register names it, detail, who decided, and when.

    A register may add extra columns carrying the same value on
    every row; registers that pass none are unchanged."""
    header = ["batch"]
    if kind_header is not None:
        header.append(kind_header)
    header += ["detail", "by", "when"]
    if extra_column is not None:
        header.append(extra_column[0])
    header.extend(column[0] for column in extra_columns)
    rows = []
    for entry in entries:
        row: list[object] = [
            _csv_cell(
                entry["batch_name"] or "not recorded"
                if batch_not_recorded
                else entry["batch_name"]
            )
        ]
        if kind_header is not None:
            row.append(
                kind_labels[str(entry["kind"])]
                if kind_labels is not None
                else entry["action"]
            )
        row += [
            _csv_cell(
                entry["detail"] or "not recorded"
                if detail_not_recorded
                else entry["detail"]
            ),
            _csv_cell(entry["actor"] or "not recorded"),
            entry["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        row.extend(column[1] for column in extra_columns)
        rows.append(row)
    return csv_text(header, rows)


def all_batch_decision_csv(
    entries: Iterable[KindDecisionRow],
    actions: Mapping[str, str],
    *,
    actor_not_recorded: bool = True,
    extra_column: tuple[str, str] | None = None,
    extra_columns: Sequence[tuple[str, str]] = (),
) -> str:
    """One row per recorded all-batch decision: the action as the
    register names it, batch, detail, who decided, and when.

    An unrecorded detail prints empty. An unrecorded actor prints
    "not recorded" unless the register prints it empty
    (actor_not_recorded=False). An unknown kind raises, as before.
    A register may add extra columns carrying the same value
    on every row; registers that pass none are unchanged.
    """
    header = ["action", "batch", "detail", "by", "when"]
    if extra_column is not None:
        header.append(extra_column[0])
    header.extend(column[0] for column in extra_columns)
    rows = []
    for entry in entries:
        row: list[object] = [
            actions[entry["kind"]],
            _csv_cell(entry["batch_name"]),
            _csv_cell(entry["detail"]),
            _csv_cell(
                entry["actor"] or "not recorded"
                if actor_not_recorded
                else entry["actor"]
            ),
            entry["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        row.extend(column[1] for column in extra_columns)
        rows.append(row)
    return csv_text(header, rows)


CorrectionDecisionCsvRowT = TypeVar(
    "CorrectionDecisionCsvRowT", bound=Mapping[str, object]
)


def correction_decision_csv(
    entries: Iterable[CorrectionDecisionCsvRowT],
    subject_columns: Sequence[tuple[str, str]],
    action: Callable[[CorrectionDecisionCsvRowT], str],
    *,
    extra_column: tuple[str, str] | None = None,
    extra_columns: Sequence[tuple[str, str]] = (),
) -> str:
    """One row per recorded correction decision: the action as the
    register names it, batch, the subject cells the register names
    (``subject_columns`` as header/key pairs), old and new value,
    reason, who decided, and when.

    The actor prints exactly as recorded, with no "not recorded"
    fallback, unlike the other decision registers; ``action`` is
    passed in because it lives with the print pages, which import
    this module. A register may add extra columns carrying the
    same value on every row; registers that pass none are
    unchanged.
    """
    header = [
        "action",
        "batch",
        *(name for name, _key in subject_columns),
        "old_value",
        "new_value",
        "reason",
        "by",
        "when",
    ]
    if extra_column is not None:
        header.append(extra_column[0])
    header.extend(column[0] for column in extra_columns)
    rows = []
    for entry in entries:
        row: list[object] = [
            action(entry),
            _csv_cell(entry["batch_name"]),
            *(_csv_cell(entry[key]) for _header, key in subject_columns),
            _csv_cell(entry["old_value"]),
            _csv_cell(entry["new_value"]),
            _csv_cell(entry["reason"]),
            _csv_cell(entry["actor"]),
            entry["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        row.extend(column[1] for column in extra_columns)
        rows.append(row)
    return csv_text(header, rows)


def action_decision_csv(
    entries: Iterable[EventRow],
    second_header: str,
    action: Callable[[EventRow], str],
    *,
    extra_column: tuple[str, str] | None = None,
) -> str:
    """One row per recorded action decision: the action as the
    register names it, the register's second column (``detail``,
    or ``shift`` for handovers), who decided, and when.

    An unrecorded detail prints empty, while an unrecorded actor
    prints "not recorded"; ``action`` takes the whole event
    because it lives with the print pages, which import this
    module. A register may add one extra column carrying the
    same value on every row; registers that pass none are
    unchanged.
    """
    header = ["action", second_header, "by", "when"]
    if extra_column is not None:
        header.append(extra_column[0])
    rows = []
    for event in entries:
        row: list[object] = [
            action(event),
            _csv_cell(event["detail"] or ""),
            _csv_cell(event["actor"] or "not recorded"),
            event["created_at"],
        ]
        if extra_column is not None:
            row.append(extra_column[1])
        rows.append(row)
    return csv_text(header, rows)


class DeliveryCsvRow(TypedDict):
    """The delivery fields the delivery register CSV writes."""

    id: int
    version_no: int | None
    format: str
    filename: str
    delivered_count: int
    excluded_count: int
    note: str | None
    created_by: str | None
    created_at: str
    recorded_date: str | None
    supersedes_id: int | None
    sha256: str


DELIVERY_CSV_HEADER = [
    "batch",
    "delivery_id",
    "version_no",
    "version_kind",
    "version_status",
    "version_reason",
    "format",
    "filename",
    "delivered_count",
    "excluded_count",
    "note",
    "created_by",
    "created_at",
    "recorded_date",
    "supersedes_id",
    "sha256",
]


def delivery_csv_row(
    batch_name: str,
    delivery: DeliveryCsvRow,
    version_kind: str,
    version_status: str,
    version_reason: str | None,
) -> list[object]:
    """One delivered file's register row, with its version's kind
    and status beside it."""
    return [
        _csv_cell(batch_name),
        delivery["id"],
        delivery["version_no"] if delivery["version_no"] is not None else "",
        _csv_cell(version_kind),
        _csv_cell(version_status),
        _csv_cell(version_reason or ""),
        _csv_cell(delivery["format"]),
        _csv_cell(delivery["filename"]),
        delivery["delivered_count"],
        delivery["excluded_count"],
        _csv_cell(delivery["note"] or ""),
        _csv_cell(delivery["created_by"] or ""),
        delivery["created_at"],
        delivery["recorded_date"] or "",
        delivery["supersedes_id"] if delivery["supersedes_id"] is not None else "",
        delivery["sha256"],
    ]


def undone_event_csv(events: Iterable[EventRow]) -> str:
    """One row per recorded undo, same rows as the sheet."""
    return csv_text(
        ["detail", "undone_by", "when"],
        (
            [
                _csv_cell(event["detail"] or ""),
                _csv_cell(event["actor"] or "not recorded"),
                event["created_at"],
            ]
            for event in events
        ),
    )


def value_change_csv(
    subject_headers: Sequence[str],
    rows: Iterable[tuple[Mapping[str, object], Sequence[object]]],
    *,
    extra_column: tuple[str, str] | None = None,
    extra_columns: Sequence[tuple[str, str]] = (),
) -> str:
    """One row per recorded value change: action, batch, the
    subject cells the register names, old and new value, reason,
    who recorded it, and when; a register may name extra
    columns whose values ride on every row."""
    header = [
        "action",
        "batch",
        *subject_headers,
        "old_value",
        "new_value",
        "reason",
        "by",
        "when",
    ]
    if extra_column is not None:
        header.append(extra_column[0])
    header.extend(column[0] for column in extra_columns)
    return csv_text(
        header,
        (
            [
                entry["action"],
                _csv_cell(entry["batch_name"]),
                *middle,
                _csv_cell(entry["old_value"]),
                _csv_cell(entry["new_value"]),
                _csv_cell(entry["reason"]),
                _csv_cell(entry["actor"]),
                entry["created_at"],
                *([extra_column[1]] if extra_column is not None else []),
                *(column[1] for column in extra_columns),
            ]
            for entry, middle in rows
        ),
    )


class AssignmentCsvRow(TypedDict):
    """The assignment fields the assignment register CSV writes."""

    external_id: str
    labeler_name: str
    kind: str
    status: str
    instruction_version_id: int | None
    created_at: str


def assignment_csv_row(
    row: AssignmentCsvRow, batch_name: str | None = None
) -> list[object]:
    """One assignment's register row, batch named when the register
    spans batches."""
    cells: list[object] = []
    if batch_name is not None:
        cells.append(_csv_cell(batch_name))
    cells += [
        _csv_cell(row["external_id"]),
        _csv_cell(row["labeler_name"]),
        _csv_cell(row["kind"]),
        _csv_cell(row["status"]),
        row["instruction_version_id"]
        if row["instruction_version_id"] is not None
        else "",
        _csv_cell(row["created_at"]),
    ]
    return cells


CORRECTION_CSV_FIELDS = [
    "external_id",
    "previous_label",
    "previous_provenance",
    "new_label",
    "previous_version_no",
    "version_no",
    "status",
    "corrected_by",
    "new_fact",
    "reason",
]


def correction_csv_cells(
    row: Mapping[str, object],
    previous_text: str,
    new_text: str,
    status: object,
) -> list[object]:
    """The correction fields every correction register CSV writes,
    between its own leading and trailing columns."""
    return [
        _csv_cell(row["external_id"]),
        _csv_cell(previous_text),
        _csv_cell(row["previous_provenance"] or ""),
        _csv_cell(new_text),
        row["previous_version_no"],
        row["version_no"],
        status,
        _csv_cell(row["corrected_by"]),
        _csv_cell(row["new_fact"]),
        _csv_cell(row["reason"]),
    ]
