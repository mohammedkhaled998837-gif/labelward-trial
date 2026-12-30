"""Project records: create, rename, merge, withdraw, delete,
restore, and assigning batches to projects."""

import json
import re
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING

from .store_batches_types import BatchRow
from .store_common import (
    StoreError,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract
from .store_projects_types import (
    ProjectHistoryRow,
    ProjectRow,
    _project_history_row,
    _project_row,
)


class StoreProjectsManageMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by Store and sibling store mixins in the Store MRO.
        def _immediate(self, what: str) -> AbstractContextManager[None]: ...

    def _project_history(
        self,
        project_id: int | None,
        batch_id: int | None,
        action: str,
        old: str | None,
        new: str | None,
        reason: str | None,
        actor: str | None,
    ) -> None:
        self.db.execute(
            "INSERT INTO project_history (project_id, batch_id, "
            "action, old_value, new_value, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                batch_id,
                action,
                old,
                new,
                (reason or "").strip() or None,
                (actor or "").strip() or None,
                now_iso(),
            ),
        )

    def project_history(self) -> list[ProjectHistoryRow]:
        return [
            _project_history_row(r)
            for r in self.db.execute("SELECT * FROM project_history ORDER BY id")
        ]

    def _require_project(self, project_id: int) -> ProjectRow:
        project = self.get_project(project_id)
        if project is None:
            raise StoreError("that project does not exist; nothing was changed")
        return project

    def get_project(self, project_id: int | None) -> ProjectRow | None:
        if project_id is None:
            return None
        row = self.db.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not row:
            return None
        batch_count = int(
            self.db.execute(
                "SELECT COUNT(*) FROM batches WHERE project_id = ?", (project_id,)
            ).fetchone()[0]
        )
        merged_into_id = row["merged_into_id"]
        merged = (
            self.db.execute(
                "SELECT name FROM projects WHERE id = ?", (merged_into_id,)
            ).fetchone()
            if merged_into_id
            else None
        )
        return _project_row(row, batch_count, str(merged["name"]) if merged else None)

    def list_projects(self) -> list[ProjectRow]:
        projects: list[ProjectRow] = []
        for r in self.db.execute(
            "SELECT id FROM projects ORDER BY name COLLATE NOCASE"
        ):
            project = self.get_project(int(r["id"]))
            if project is not None:
                projects.append(project)
        return projects

    @staticmethod
    def _require_actor_reason(
        actor: str | None,
        reason: str | None,
        action: str,
        need_reason: bool = True,
    ) -> None:
        check_no_control_chars(actor or "", f"who {action}")
        check_no_control_chars(reason or "", "written reason", allow_newlines=True)
        if not (actor or "").strip():
            raise StoreError(f"name who {action}; nothing was changed")
        if need_reason and not (reason or "").strip():
            raise StoreError(f"{action} needs a written reason; nothing was changed")
        check_name_length((actor or "").strip(), "actor name")
        check_text_length((reason or "").strip(), "written reason")

    def create_project(self, name: str | None, actor: str | None) -> ProjectRow:
        check_no_control_chars(name or "", "project name")
        check_no_control_chars(actor or "", "who creates the project")
        name = canonical_name(name)
        if not name:
            raise StoreError("name the project; nothing was created")
        check_name_length(name, "project name")
        if not (actor or "").strip():
            raise StoreError("name who creates the project; nothing was created")
        with self._immediate("creating a project"):
            clash = next(
                (
                    row
                    for row in self.db.execute("SELECT id, name FROM projects")
                    if identity_key(row["name"]) == identity_key(name)
                ),
                None,
            )
            if clash:
                raise StoreError(
                    f"a project named {clash['name']!r} already exists "
                    f"(#{clash['id']}); choose it instead of creating "
                    "it again. Nothing was created"
                )
            cur = self.db.execute(
                "INSERT INTO projects (name, created_by, created_at) VALUES (?, ?, ?)",
                (name, (actor or "").strip(), now_iso()),
            )
            project_id = cur.lastrowid
            if project_id is None:
                raise StoreError("the project was not created; nothing was created")
            self._project_history(project_id, None, "create", None, name, None, actor)
            return self._require_project(project_id)

    def rename_project(
        self,
        project_id: int,
        new_name: str | None,
        actor: str | None,
        reason: str | None = None,
    ) -> ProjectRow:
        check_no_control_chars(new_name or "", "project name")
        check_no_control_chars(actor or "", "who renames the project")
        check_no_control_chars(reason or "", "written reason", allow_newlines=True)
        new_name = canonical_name(new_name)
        if not new_name:
            raise StoreError("name the project; nothing was changed")
        check_name_length(new_name, "project name")
        if not (actor or "").strip():
            raise StoreError("name who renames the project; nothing was changed")
        with self._immediate("renaming a project"):
            project = self.get_project(project_id)
            if project is None:
                raise StoreError("that project does not exist; nothing was changed")
            clash = next(
                (
                    row
                    for row in self.db.execute(
                        "SELECT id, name FROM projects WHERE id != ?", (project_id,)
                    )
                    if identity_key(row["name"]) == identity_key(new_name)
                ),
                None,
            )
            if clash:
                raise StoreError(
                    f"a project named {clash['name']!r} already exists "
                    f"(#{clash['id']}); nothing was renamed"
                )
            self.db.execute(
                "UPDATE projects SET name = ? WHERE id = ?", (new_name, project_id)
            )
            self._project_history(
                project_id, None, "rename", project["name"], new_name, reason, actor
            )
            return self._require_project(project_id)

    def merge_projects(
        self, project_id: int, into_id: int, actor: str | None, reason: str | None
    ) -> ProjectRow:
        self._require_actor_reason(actor, reason, "merges projects")
        if project_id == into_id:
            raise StoreError("a project cannot merge into itself; nothing was merged")
        # Checks inside BEGIN IMMEDIATE: opposite merges A->B and
        # B->A (or one project into two targets) cannot both pass;
        # the loser re-reads the winner's merge and is refused by
        # name, so no cycle and no double merge history is left.
        with self._immediate("merging projects"):
            project = self.get_project(project_id)
            target = self.get_project(into_id)
            if project is None or target is None:
                raise StoreError("both projects must exist; nothing was merged")
            if project["merged_into_id"] or project["withdrawn_at"]:
                raise StoreError(f"{project['name']} is not active; nothing was merged")
            if target["merged_into_id"] or target["withdrawn_at"]:
                raise StoreError(f"{target['name']} is not active; nothing was merged")
            batch_ids = [
                r["id"]
                for r in self.db.execute(
                    "SELECT id FROM batches WHERE project_id = ? ORDER BY id",
                    (project_id,),
                )
            ]
            # An archived batch is read-only: merging must not move
            # it to another project behind the archive.
            for batch_id in batch_ids:
                self._refuse_archived_batch(int(batch_id))
            self.db.execute(
                "UPDATE batches SET project_id = ? WHERE project_id = ?",
                (into_id, project_id),
            )
            self.db.execute(
                "UPDATE projects SET merged_into_id = ? WHERE id = ?",
                (into_id, project_id),
            )
            self._project_history(
                project_id,
                None,
                "merge",
                project["name"],
                json.dumps(
                    {
                        "into_id": into_id,
                        "into_name": target["name"],
                        "batch_ids": batch_ids,
                    }
                ),
                reason,
                actor,
            )
            return self._require_project(project_id)

    def unmerge_project(
        self, project_id: int, actor: str | None, reason: str | None
    ) -> ProjectRow:
        self._require_actor_reason(actor, reason, "unmerges a project")
        with self._immediate("unmerging a project"):
            project = self.get_project(project_id)
            if project is None or not project["merged_into_id"]:
                raise StoreError("that project is not merged; nothing was changed")
            merge_row = self.db.execute(
                "SELECT * FROM project_history WHERE project_id = ? "
                "AND action = 'merge' ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            batch_ids: list[int] = []
            if merge_row:
                try:
                    loaded: object = json.loads(merge_row["new_value"] or "{}")
                except ValueError:
                    loaded = {}
                if isinstance(loaded, dict):
                    stored = loaded.get("batch_ids", [])
                    if isinstance(stored, list):
                        batch_ids = [
                            entry for entry in stored if isinstance(entry, int)
                        ]
            for batch_id in batch_ids:
                # Only batches still in the merge target move back;
                # a batch reassigned since stays where the lead
                # put it. An archived batch is read-only, so one
                # that would move back refuses the whole unmerge.
                batch = self.get_batch(batch_id)
                if batch is not None and (
                    batch["project_id"] == project["merged_into_id"]
                ):
                    self._refuse_archived_batch(batch_id)
            for batch_id in batch_ids:
                self.db.execute(
                    "UPDATE batches SET project_id = ? WHERE id = ? AND project_id = ?",
                    (project_id, batch_id, project["merged_into_id"]),
                )
            self.db.execute(
                "UPDATE projects SET merged_into_id = NULL WHERE id = ?", (project_id,)
            )
            self._project_history(
                project_id,
                None,
                "unmerge",
                project["merged_into_name"],
                project["name"],
                reason,
                actor,
            )
            return self._require_project(project_id)

    def withdraw_project(
        self, project_id: int, actor: str | None, reason: str | None
    ) -> ProjectRow:
        self._require_actor_reason(actor, reason, "withdraws a project")
        with self._immediate("withdrawing a project"):
            project = self.get_project(project_id)
            if project is None:
                raise StoreError("that project does not exist; nothing was changed")
            if project["batch_count"]:
                raise StoreError(
                    f"{project['name']} has {project['batch_count']} "
                    "batch(es); a project with batches cannot be "
                    "withdrawn or deleted. Reassign its batches "
                    "first, with a reason. Nothing was changed"
                )
            self.db.execute(
                "UPDATE projects SET withdrawn_at = ?, "
                "withdraw_reason = ? WHERE id = ?",
                (now_iso(), (reason or "").strip(), project_id),
            )
            self._project_history(
                project_id, None, "withdraw", project["name"], None, reason, actor
            )
            return self._require_project(project_id)

    def delete_project(
        self, project_id: int, actor: str | None, reason: str | None
    ) -> ProjectRow:
        # Nothing is deleted (RULES): withdrawing is the screen
        # action, and it refuses while batches remain.
        return self.withdraw_project(project_id, actor, reason)

    def restore_project(
        self, project_id: int, actor: str | None, reason: str | None
    ) -> ProjectRow:
        self._require_actor_reason(actor, reason, "restores a project")
        with self._immediate("restoring a project"):
            project = self.get_project(project_id)
            if project is None or not project["withdrawn_at"]:
                raise StoreError("that project is not withdrawn; nothing was changed")
            self.db.execute(
                "UPDATE projects SET withdrawn_at = NULL, "
                "withdraw_reason = NULL WHERE id = ?",
                (project_id,),
            )
            self._project_history(
                project_id, None, "restore", None, project["name"], reason, actor
            )
            return self._require_project(project_id)

    def assign_batch_project(
        self,
        batch_id: int,
        answer: str | None,
        actor: str | None,
        reason: str | None,
    ) -> BatchRow | None:
        self._require_actor_reason(actor, reason, "changes a batch's project")
        # Checked before a "new:" answer creates its project, so a
        # refused assignment leaves no orphan project behind. An
        # archived batch is read-only.
        if self.get_batch(batch_id) is None:
            raise StoreError("that batch does not exist; nothing was changed")
        self._refuse_archived_batch(batch_id)
        raw_answer = str(answer or "")
        answer = raw_answer.strip(" \t")
        if answer.startswith("new:"):
            check_no_control_chars(raw_answer, "project name")
        else:
            # Read the answer as typed: strip() would silently
            # drop whitespace control characters around it.
            check_no_control_chars(raw_answer, "project answer")
        if answer == "none":
            project_id, new_name = None, None
        elif answer.startswith("existing:"):
            # Plain digits only: raw int() also reads 1_0 as
            # project 10 and +1 as project 1, silently.
            if not re.fullmatch(r"\d+", answer.split(":", 1)[1]):
                raise StoreError(
                    f"project answer {answer!r} is not a project; nothing changed"
                )
            try:
                project_id = int(answer.split(":", 1)[1])
            except ValueError:
                raise StoreError(
                    "choose an existing project, a new project by "
                    "name, or explicitly No project; nothing changed"
                ) from None
            new_name = None
        elif answer.startswith("new:"):
            new_name = answer[4:].strip()
            if not new_name:
                raise StoreError("name the new project; nothing was changed")
            project_id = self.create_project(new_name, actor)["id"]
        else:
            raise StoreError(
                "choose the batch's project \u2014 existing, new by "
                "name, or explicitly No project (Unassigned); "
                "nothing is preselected and nothing was changed"
            )
        with self._immediate("changing a batch's project"):
            batch = self.get_batch(batch_id)
            if batch is None:
                raise StoreError("that batch does not exist; nothing was changed")
            if project_id is not None:
                project = self.get_project(project_id)
                if project is None:
                    raise StoreError("that project does not exist; nothing was changed")
                if project["withdrawn_at"]:
                    raise StoreError(
                        f"project {project['name']!r} is withdrawn "
                        f"({project['withdrawn_at']}); restore it "
                        "first or choose an active project; "
                        "nothing was changed"
                    )
                if project["merged_into_id"]:
                    raise StoreError(
                        f"project {project['name']!r} was merged "
                        "into another project and is not active; "
                        "nothing was changed"
                    )
                new_name = project["name"]
            self.db.execute(
                "UPDATE batches SET project_id = ? WHERE id = ?", (project_id, batch_id)
            )
            self._project_history(
                project_id,
                batch_id,
                "assign-batch",
                batch["project_name"] or "Unassigned",
                new_name or "Unassigned",
                reason,
                actor,
            )
            return self.get_batch(batch_id)

    # ------------------------------------------------- archive/retention
    # Owner: the QA lead chooses folder and retention; nothing is
    # preselected and no purge is scheduled. SQLite backup API and
    # integrity_check: https://sqlite.org/backup.html ,
    # https://sqlite.org/pragma.html#pragma_integrity_check .
