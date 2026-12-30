"""Domain methods split from store.py; behavior unchanged."""

import json
import sqlite3
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .store_admin_types import EventRow, event_row
from .store_common import (
    ActionDecisionRow,
    StoreError,
    action_decision_events,
    actual_date,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    entry_date,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract
from .store_instructions_attach import StoreInstructionsAttachMixin
from .store_instructions_causes import StoreInstructionsCausesMixin
from .store_instructions_types import (
    InstructionSetRow,
    InstructionVersionRow,
    instruction_set_row,
)

MAX_INSTRUCTION_TEXT = 50000


InstructionAttachmentDecisionRow4055 = ActionDecisionRow


def _check_instruction_text(text: str) -> None:
    if len(text) > MAX_INSTRUCTION_TEXT:
        raise StoreError(
            f"instruction text is {len(text)} characters; the limit "
            f"is {MAX_INSTRUCTION_TEXT}; shorten it or split it into "
            "versions; nothing was recorded"
        )


class StoreInstructionsMixin(
    StoreInstructionsAttachMixin, StoreInstructionsCausesMixin, StoreContract
):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _instruction_version_dict(
            self, row: sqlite3.Row
        ) -> InstructionVersionRow: ...

    def _get_instruction_version(self, version_id: int) -> InstructionVersionRow | None:
        row = self.db.execute(
            "SELECT v.*, s.name AS set_name, s.label_set_json "
            "FROM instruction_versions v "
            "JOIN instruction_sets s ON s.id = v.instruction_set_id "
            "WHERE v.id = ?",
            (version_id,),
        ).fetchone()
        return self._instruction_version_dict(row) if row else None

    def _read_version(self, version_id: int) -> InstructionVersionRow:
        recorded = self._get_instruction_version(version_id)
        if recorded is None:
            raise StoreError(
                "the instruction version could not be read back; nothing was changed"
            )
        return recorded

    def list_instruction_sets(self) -> list[InstructionSetRow]:
        sets: list[InstructionSetRow] = []
        for row in self.db.execute("SELECT * FROM instruction_sets ORDER BY id"):
            versions = [
                self._read_version(int(r["id"]))
                for r in self.db.execute(
                    "SELECT id FROM instruction_versions "
                    "WHERE instruction_set_id = ? ORDER BY version_no",
                    (int(row["id"]),),
                )
            ]
            sets.append(instruction_set_row(row, versions))
        return sets

    def create_instruction_set(
        self,
        name: str,
        label_set: Sequence[str] | None,
        text: str | None,
        created_by: str | None,
    ) -> InstructionSetRow:
        check_no_control_chars(name, "instruction set name")
        for entry in label_set or []:
            check_no_control_chars(entry, "label name")
        check_no_control_chars(text or "", "instruction text", allow_newlines=True)
        check_no_control_chars(created_by or "", "who wrote the instructions")
        name = canonical_name(name)
        text = (text or "").strip()
        created_by = (created_by or "").strip()
        labels = [
            x for x in (canonical_name(entry) for entry in (label_set or [])) if x
        ]
        if not name:
            raise StoreError("name the instruction set")
        check_name_length(name, "instruction set name")
        if not labels:
            raise StoreError(
                "choose the label set these instructions are for; nothing is assumed"
            )
        for label in labels:
            check_name_length(label, "label name")
        seen: dict[str, str] = {}
        duplicates = []
        for label in labels:
            key = identity_key(label)
            if key in seen:
                duplicates.append(f"{label!r} (already {seen[key]!r})")
            else:
                seen[key] = label
        if duplicates:
            raise StoreError(
                "duplicate label(s) in the label set: "
                + ", ".join(duplicates)
                + "; label identity ignores letter case and "
                "format characters and whitespace, and each label may appear "
                "once; nothing was created"
            )
        if not text:
            raise StoreError(
                "instruction text is required; an empty version is not recorded"
            )
        _check_instruction_text(text)
        if not created_by:
            raise StoreError("record who wrote the instructions")
        existing = next(
            (
                str(r["name"])
                for r in self.db.execute("SELECT name FROM instruction_sets")
                if identity_key(str(r["name"])) == identity_key(name)
            ),
            None,
        )
        if existing is not None:
            raise StoreError(
                f"an instruction set named {existing!r} exists; "
                f"{name!r} is the same name (identity ignores letter "
                "case, format characters, and whitespace); nothing was created"
            )
        with self.db:
            cur = self.db.execute(
                "INSERT INTO instruction_sets (name, label_set_json, "
                "created_by, created_at) VALUES (?, ?, ?, ?)",
                (name, json.dumps(labels, ensure_ascii=False), created_by, now_iso()),
            )
            set_id = cur.lastrowid
            if set_id is None:
                raise StoreError(
                    "the instruction set could not be recorded; nothing was created"
                )
            self.db.execute(
                "INSERT INTO instruction_versions (instruction_set_id, "
                "version_no, text, reason, status, created_by, "
                "created_at, activated_by, activated_at) "
                "VALUES (?, 1, ?, NULL, 'in-force', ?, ?, ?, ?)",
                (set_id, text, created_by, now_iso(), created_by, now_iso()),
            )
            self._event(
                None,
                None,
                "instruction-set-created",
                created_by,
                f"{name} version 1 in force",
            )
        created = [s for s in self.list_instruction_sets() if s["id"] == set_id]
        if not created:
            raise StoreError(
                "the instruction set could not be read back; nothing was changed"
            )
        return created[0]

    def add_instruction_version(
        self, set_id: int, text: str | None, reason: str | None, created_by: str | None
    ) -> InstructionVersionRow:
        check_no_control_chars(text or "", "instruction text", allow_newlines=True)
        check_no_control_chars(
            reason or "", "instruction version reason", allow_newlines=True
        )
        check_no_control_chars(created_by or "", "who wrote the instructions")
        text = (text or "").strip()
        reason = (reason or "").strip()
        created_by = (created_by or "").strip()
        if not text:
            raise StoreError(
                "instruction text is required; an empty version is not recorded"
            )
        _check_instruction_text(text)
        if not reason:
            raise StoreError(
                "write why this version exists (a typo correction is a "
                "new version with its reason, never an edit)"
            )
        if not created_by:
            raise StoreError("record who wrote the instructions")
        if not self.db.execute(
            "SELECT id FROM instruction_sets WHERE id = ?", (set_id,)
        ).fetchone():
            raise StoreError("instruction set not found")
        next_no = int(
            self.db.execute(
                "SELECT COALESCE(MAX(version_no), 0) + 1 AS n "
                "FROM instruction_versions WHERE instruction_set_id = ?",
                (set_id,),
            ).fetchone()["n"]
        )
        with self.db:
            cur = self.db.execute(
                "INSERT INTO instruction_versions (instruction_set_id, "
                "version_no, text, reason, status, created_by, created_at) "
                "VALUES (?, ?, ?, ?, 'upcoming', ?, ?)",
                (set_id, next_no, text, reason, created_by, now_iso()),
            )
            version_id = cur.lastrowid
            if version_id is None:
                raise StoreError(
                    "the instruction version could not be recorded; "
                    "nothing was recorded"
                )
            self._event(
                None,
                None,
                "instruction-version-added",
                created_by,
                f"version {next_no} upcoming: {reason}",
            )
        return self._read_version(version_id)

    def activate_instruction_version(
        self, version_id: int, actor: str | None, activated_date: str | None = None
    ) -> InstructionVersionRow:
        check_no_control_chars(actor or "", "who put this version in force")
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("record who put this version in force")
        version = self._get_instruction_version(version_id)
        if not version:
            raise StoreError("instruction version not found")
        if version["status"] != "upcoming":
            raise StoreError(
                f"{version['label']} is {version['status']}; only an "
                "upcoming version can be put in force"
            )
        # Putting a version in force happens now and supersedes the
        # current one at once, so its date already happened.
        activated_on = actual_date(activated_date, "activation date") or entry_date()
        with self.db:
            self.db.execute(
                "UPDATE instruction_versions SET status = 'superseded' "
                "WHERE instruction_set_id = ? AND status = 'in-force'",
                (version["instruction_set_id"],),
            )
            self.db.execute(
                "UPDATE instruction_versions SET status = 'in-force', "
                "activated_by = ?, activated_at = ?, "
                "activated_date = ? WHERE id = ?",
                (
                    actor,
                    now_iso(),
                    activated_on,
                    version_id,
                ),
            )
            self._event(
                None,
                None,
                "instruction-version-activated",
                actor,
                f"{version['label']} in force for batches "
                "attached from now; earlier batches keep citing "
                "their own version",
            )
        return self._read_version(version_id)

    def withdraw_instruction_version(
        self, version_id: int, actor: str | None, reason: str | None
    ) -> InstructionVersionRow:
        check_no_control_chars(actor or "", "who withdraws it")
        check_no_control_chars(reason or "", "withdrawal reason", allow_newlines=True)
        actor = (actor or "").strip()
        reason = (reason or "").strip()
        if not actor or not reason:
            raise StoreError("record who withdraws it and why")
        version = self._get_instruction_version(version_id)
        if not version:
            raise StoreError("instruction version not found")
        used = int(
            self.db.execute(
                "SELECT (SELECT COUNT(*) FROM batches "
                "WHERE instruction_version_id = ?) + "
                "(SELECT COUNT(*) FROM assignments "
                "WHERE instruction_version_id = ?) AS n",
                (version_id, version_id),
            ).fetchone()["n"]
        )
        if used:
            raise StoreError(
                f"{version['label']} is cited by {used} batch/assignment "
                "record(s) and cannot be withdrawn; write a new version "
                "with the correction and its reason instead"
            )
        if version["status"] == "withdrawn":
            raise StoreError(f"{version['label']} is already withdrawn")
        with self.db:
            self.db.execute(
                "UPDATE instruction_versions SET status = 'withdrawn', "
                "withdrawn_by = ?, withdrawn_at = ?, withdraw_reason = ? "
                "WHERE id = ?",
                (actor, now_iso(), reason, version_id),
            )
            self._event(
                None,
                None,
                "instruction-version-withdrawn",
                actor,
                f"{version['label']}: {reason}",
            )
        return self._read_version(version_id)

    def list_instruction_decision_events(self) -> list[EventRow]:
        """Every instruction decision event, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('instruction-set-created', "
                "'instruction-version-added', "
                "'instruction-version-activated', "
                "'instruction-version-withdrawn') "
                "ORDER BY id DESC"
            )
        ]

    def list_instruction_attachment_decision_events4055(
        self,
    ) -> list[InstructionAttachmentDecisionRow4055]:
        """Every recorded instruction attach/detach across batches,
        newest first."""
        return action_decision_events(
            self.db,
            {
                "instructions-attached": "attached",
                "instructions-detached": "detached",
            },
            missing_batch="not recorded",
        )

    # ------------------------------------ repeated errors (item 4b)
    # An error is an original answer differing from an agreed or
    # adjudicated final. Patterns group by labeler, chose -> final,
    # and the instruction version the assignment cited. The program
    # offers no diagnosis: cause categories are the lead's own
    # taxonomy, recorded per pattern, and uncategorised errors are
    # counted in the open.
