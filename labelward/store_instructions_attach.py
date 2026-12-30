"""Attaching instruction sets to batches."""

import sqlite3
from typing import TYPE_CHECKING

from .store_batches_types import BatchRow
from .store_common import (
    StoreError,
    check_no_control_chars,
)
from .store_contract import StoreContract
from .store_instructions_types import (
    AssignmentVersionRow,
    BatchInstructionsRow,
    CitationCorrectionRow,
    InstructionVersionRow,
)


class StoreInstructionsAttachMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _instruction_version_dict(
            self, row: sqlite3.Row
        ) -> InstructionVersionRow: ...

    if TYPE_CHECKING:

        def _get_instruction_version(
            self, version_id: int
        ) -> InstructionVersionRow | None: ...

        # Provided by a sibling store mixin in the Store MRO.

    def batch_instructions(self, batch: BatchRow) -> BatchInstructionsRow | None:
        version_id = batch.get("instruction_version_id")
        if not version_id:
            return None
        version = self._get_instruction_version(version_id)
        if not version:
            return None
        correction: CitationCorrectionRow | None = None
        for event in self.db.execute(
            "SELECT actor, detail, created_at FROM events "
            "WHERE batch_id = ? AND kind = 'instructions-attached' "
            "ORDER BY id DESC",
            (batch["id"],),
        ):
            if event["detail"] and event["detail"].startswith(
                "citation corrected from "
            ):
                correction = {
                    "detail": str(event["detail"]),
                    "actor": (
                        str(event["actor"]) if event["actor"] is not None else None
                    ),
                    "created_at": str(event["created_at"]),
                }
                break
        assignment_versions: list[AssignmentVersionRow] = []
        for row in self.db.execute(
            "SELECT a.instruction_version_id AS vid, COUNT(*) AS n "
            "FROM assignments a WHERE a.batch_id = ? AND "
            "a.instruction_version_id IS NOT NULL "
            "GROUP BY a.instruction_version_id "
            "ORDER BY a.instruction_version_id",
            (batch["id"],),
        ):
            cited = self._get_instruction_version(int(row["vid"]))
            if cited:
                assignment_versions.append(
                    {
                        "version_id": cited["id"],
                        "version_no": cited["version_no"],
                        "set_name": cited["set_name"],
                        "label": cited["label"],
                        "assignments": int(row["n"]),
                    }
                )
        return {
            "assignment_versions": assignment_versions,
            "citation_correction": correction,
            "instruction_set_id": version["instruction_set_id"],
            "set_name": version["set_name"],
            "version_id": version["id"],
            "version_no": version["version_no"],
            "status": version["status"],
            "text": version["text"],
            "reason": version["reason"],
            "created_by": version["created_by"],
            "created_at": version["created_at"],
        }

    def attach_instructions(
        self,
        batch_id: int,
        version_id: int,
        actor: str | None,
        reason: str | None = None,
    ) -> BatchInstructionsRow | None:
        check_no_control_chars(actor or "", "who attached the instructions")
        check_no_control_chars(
            reason or "", "citation correction reason", allow_newlines=True
        )
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("record who attached the instructions")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError("batch not found")
        self._refuse_archived_batch(batch_id)
        version = self._get_instruction_version(version_id)
        if not version:
            raise StoreError("instruction version not found")
        if version["status"] == "withdrawn":
            raise StoreError(f"{version['label']} is withdrawn")
        current_id = batch.get("instruction_version_id")
        if current_id == version_id:
            raise StoreError(
                f"{version['label']} is already attached to this "
                "batch; nothing was changed and the recorded "
                "citation history is kept"
            )
        citation_correction = bool(
            current_id and current_id != version_id and (reason or "").strip()
        )
        if version["status"] != "in-force" and not citation_correction:
            raise StoreError(
                f"{version['label']} is {version['status']}, not in "
                "force; only the in-force version can be attached to "
                "a batch. Put it in force first, or correct an "
                "existing citation with a written reason naming "
                "both versions. Nothing was attached"
            )
        if sorted(version["label_set"]) != sorted(batch["label_set"]):
            raise StoreError(
                f"{version['label']} is for labels "
                f"{', '.join(version['label_set'])}; this batch uses "
                f"{', '.join(batch['label_set'])}; nothing was attached"
            )
        current = batch.get("instruction_version_id")
        # Correcting a citation after work started: submitted
        # assignments keep the version they worked under; only
        # unsubmitted assignments move, and the reason is recorded.
        if current and current != version_id and not (reason or "").strip():
            raise StoreError(
                "this batch already cites another version; write "
                "why the citation is being corrected"
            )
        with self.db:
            self.db.execute(
                "UPDATE batches SET instruction_version_id = ? WHERE id = ?",
                (version_id, batch_id),
            )
            if current:
                self.db.execute(
                    "UPDATE assignments SET instruction_version_id = ? "
                    "WHERE batch_id = ? AND status IN "
                    "('pending', 'rework')",
                    (version_id, batch_id),
                )
            else:
                # First attach: the lead declares this version for
                # the batch, including answers imported with it.
                self.db.execute(
                    "UPDATE assignments SET instruction_version_id = ? "
                    "WHERE batch_id = ? AND "
                    "instruction_version_id IS NULL",
                    (version_id, batch_id),
                )
            detail = version["label"]
            if current and current != version_id:
                old = self._get_instruction_version(current)
                if old is None:
                    raise StoreError(
                        "the cited instruction version could not be "
                        "read back; nothing was attached"
                    )
                detail = (
                    f"citation corrected from {old['label']} to "
                    f"{version['label']}: {(reason or '').strip()}"
                )
            elif reason:
                detail += f": {reason.strip()}"
            self._event(batch_id, None, "instructions-attached", actor, detail)
        batch_after = self.get_batch(batch_id)
        if batch_after is None:
            raise StoreError("batch not found")
        return self.batch_instructions(batch_after)

    def detach_instructions(
        self, batch_id: int, actor: str | None, reason: str | None
    ) -> None:
        check_no_control_chars(actor or "", "who detaches it")
        check_no_control_chars(reason or "", "detachment reason", allow_newlines=True)
        actor = (actor or "").strip()
        reason = (reason or "").strip()
        if not actor or not reason:
            raise StoreError("record who detaches it and why")
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError("batch not found")
        self._refuse_archived_batch(batch_id)
        if not batch.get("instruction_version_id"):
            raise StoreError("no instructions are attached to this batch")
        assigned = int(
            self.db.execute(
                "SELECT COUNT(*) AS n FROM assignments WHERE batch_id = ?",
                (batch_id,),
            ).fetchone()["n"]
        )
        if assigned:
            raise StoreError(
                "assignments already cite the attached version; the "
                "citation cannot be erased. Attach the correct version "
                "with a written reason instead"
            )
        with self.db:
            self.db.execute(
                "UPDATE batches SET instruction_version_id = NULL WHERE id = ?",
                (batch_id,),
            )
            self._event(batch_id, None, "instructions-detached", actor, reason)
        return None
