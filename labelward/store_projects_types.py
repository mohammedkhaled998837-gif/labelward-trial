"""Row shapes for store_projects_manage.

The TypedDicts name every stored column the project methods return,
checked against store_core_schema; the builders narrow each sqlite
row field by field instead of assuming its shape. Behavior unchanged.
"""

import sqlite3
from typing import TypedDict


class ProjectRow(TypedDict):
    """One projects table row, as get_project returns it: the stored
    columns plus the batch count and the merge target's name the
    screens show."""

    id: int
    name: str
    created_by: str
    created_at: str
    merged_into_id: int | None
    withdrawn_at: str | None
    withdraw_reason: str | None
    batch_count: int
    merged_into_name: str | None


class ProjectHistoryRow(TypedDict):
    """One project_history table row, as project_history returns it."""

    id: int
    project_id: int | None
    batch_id: int | None
    action: str
    old_value: str | None
    new_value: str | None
    reason: str | None
    actor: str | None
    created_at: str


def _opt_str(value: object) -> str | None:
    return str(value) if value is not None else None


def _opt_int(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _project_row(
    row: sqlite3.Row, batch_count: int, merged_into_name: str | None
) -> ProjectRow:
    return {
        "id": int(row["id"]),
        "name": str(row["name"]),
        "created_by": str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "merged_into_id": _opt_int(row["merged_into_id"]),
        "withdrawn_at": _opt_str(row["withdrawn_at"]),
        "withdraw_reason": _opt_str(row["withdraw_reason"]),
        "batch_count": batch_count,
        "merged_into_name": merged_into_name,
    }


def _project_history_row(row: sqlite3.Row) -> ProjectHistoryRow:
    return {
        "id": int(row["id"]),
        "project_id": _opt_int(row["project_id"]),
        "batch_id": _opt_int(row["batch_id"]),
        "action": str(row["action"]),
        "old_value": _opt_str(row["old_value"]),
        "new_value": _opt_str(row["new_value"]),
        "reason": _opt_str(row["reason"]),
        "actor": _opt_str(row["actor"]),
        "created_at": str(row["created_at"]),
    }
