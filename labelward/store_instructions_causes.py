"""Error-cause categories: the named reasons a label was wrong."""

import sqlite3
from typing import TypedDict

from .store_admin_types import EventRow, event_row
from .store_common import (
    StoreError,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract


class CauseCategoryRow(TypedDict):
    """One cause_categories row, as stored and returned to callers."""

    id: int
    name: str
    created_by: str
    created_at: str


def pattern_causes(db: sqlite3.Connection) -> dict[tuple[int, str, str, int], str]:
    """The recorded cause name by labeler, chosen label, final
    label, and instruction version."""
    return {
        (
            int(r["labeler_id"]),
            str(r["chose"]),
            str(r["final"]),
            int(r["instruction_version_id"]),
        ): str(r["cause_name"])
        for r in db.execute(
            "SELECT pc.*, cc.name AS cause_name FROM pattern_causes pc "
            "JOIN cause_categories cc ON cc.id = pc.cause_id"
        )
    }


def _category_row(row: sqlite3.Row) -> CauseCategoryRow:
    return {
        "id": int(row["id"]),
        "name": str(row["name"]),
        "created_by": str(row["created_by"]),
        "created_at": str(row["created_at"]),
    }


class StoreInstructionsCausesMixin(StoreContract):
    # Provided by the host store class this mixin is combined into.

    def add_cause_category(self, name: str, created_by: str) -> CauseCategoryRow:
        check_no_control_chars(name or "", "cause category name")
        check_no_control_chars(created_by or "", "who named the category")
        name = canonical_name(name)
        created_by = (created_by or "").strip()
        if not name:
            raise StoreError("name the cause category (your taxonomy)")
        check_name_length(name, "cause category name")
        if not created_by:
            raise StoreError("record who named the category")
        existing = next(
            (
                str(r["name"])
                for r in self.db.execute("SELECT name FROM cause_categories")
                if identity_key(r["name"]) == identity_key(name)
            ),
            None,
        )
        if existing is not None:
            raise StoreError(
                f"a cause category named {existing!r} exists; "
                f"{name!r} is the same name (identity ignores letter "
                "case, format characters, and whitespace); nothing was created"
            )
        with self.db:
            cur = self.db.execute(
                "INSERT INTO cause_categories (name, created_by, "
                "created_at) VALUES (?, ?, ?)",
                (name, created_by, now_iso()),
            )
            category_id = cur.lastrowid
        row = self.db.execute(
            "SELECT * FROM cause_categories WHERE id = ?", (category_id,)
        ).fetchone()
        return _category_row(row)

    def list_cause_categories(self) -> list[CauseCategoryRow]:
        return [
            _category_row(r)
            for r in self.db.execute("SELECT * FROM cause_categories ORDER BY name")
        ]

    def rename_cause_category(
        self, category_id: int, new_name: str, actor: str
    ) -> CauseCategoryRow:
        check_no_control_chars(new_name or "", "cause category name")
        check_no_control_chars(actor or "", "who renamed the category")
        new_name = canonical_name(new_name)
        if not new_name:
            raise StoreError("name the cause category")
        check_name_length(new_name, "cause category name")
        row = self.db.execute(
            "SELECT * FROM cause_categories WHERE id = ?", (category_id,)
        ).fetchone()
        if not row:
            raise StoreError("cause category not found")
        existing = next(
            (
                str(r["name"])
                for r in self.db.execute(
                    "SELECT name FROM cause_categories WHERE id != ?", (category_id,)
                )
                if identity_key(r["name"]) == identity_key(new_name)
            ),
            None,
        )
        if existing is not None:
            raise StoreError(
                f"a cause category named {existing!r} exists; "
                f"{new_name!r} is the same name (identity ignores "
                "letter case, format characters, and whitespace); nothing "
                "was saved"
            )
        with self.db:
            self.db.execute(
                "UPDATE cause_categories SET name = ? WHERE id = ?",
                (new_name, category_id),
            )
            self._event(
                None,
                None,
                "cause-category-renamed",
                actor,
                f"{row['name']} -> {new_name}",
            )
        renamed = self.db.execute(
            "SELECT * FROM cause_categories WHERE id = ?", (category_id,)
        ).fetchone()
        return _category_row(renamed)

    def remove_cause_category(self, category_id: int, actor: str) -> None:
        check_no_control_chars(actor or "", "who removed the category")
        row = self.db.execute(
            "SELECT * FROM cause_categories WHERE id = ?", (category_id,)
        ).fetchone()
        if not row:
            raise StoreError("cause category not found")
        used = int(
            self.db.execute(
                "SELECT COUNT(*) AS n FROM pattern_causes WHERE cause_id = ?",
                (category_id,),
            ).fetchone()["n"]
        )
        if used:
            raise StoreError(
                f"{row['name']!r} is recorded on {used} error pattern(s) "
                "and cannot be removed; clear those patterns first or "
                "rename the category"
            )
        with self.db:
            self.db.execute("DELETE FROM cause_categories WHERE id = ?", (category_id,))
            self._event(None, None, "cause-category-removed", actor, str(row["name"]))

    def list_cause_category_events(self) -> list[EventRow]:
        """Every category rename/removal, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('cause-category-renamed', 'cause-category-removed') "
                "ORDER BY id DESC"
            )
        ]
