"""Period/project/labeler POST actions split from web.py; behavior unchanged."""

import re
from urllib.parse import quote

from .store_common import StoreError
from .web_post_admin_ops import HandlerPostAdminOpsMixin
from .web_post_admin_people import HandlerPostAdminPeopleMixin
from .web_post_types import PostContext, checkbox


class HandlerPostAdminMixin(HandlerPostAdminPeopleMixin, HandlerPostAdminOpsMixin):
    def _post_admin(self, ctx: PostContext) -> str | tuple[int, bytes] | None:
        for group in (
            self._post_admin_periods_projects,
            self._post_admin_labelers_wages,
            self._post_admin_quiz_handover_notes,
        ):
            result = group(ctx)
            if result is not None:
                return result
        return None

    def _post_admin_periods_projects(
        self, ctx: PostContext
    ) -> str | tuple[int, bytes] | None:
        (
            store,
            path,
            fields,
            field,
            int_field,
        ) = (
            ctx.store,
            ctx.path,
            ctx.fields,
            ctx.field,
            ctx.int_field,
        )
        if path == "/periods/fiscal":
            store.set_fiscal_start_month(
                field("month"), field("actor"), reason=field("reason") or None
            )
            return "/periods?msg=Fiscal+start+saved"
        if path == "/periods/issue":
            report = store.issue_period(
                field("level"),
                field("period"),
                issuer=field("issuer"),
                issued_date=field("issued_date"),
                note=field("note"),
                no_note=checkbox(fields, "no_note", "no-note confirmation"),
                reason=field("reason") or None,
            )
            if report is None:
                raise StoreError(
                    "the issued report could not be read back; nothing was saved"
                )
            return (
                f"/periods?level={quote(field('level'))}"
                f"&period={quote(field('period'))}&msg="
                + quote(
                    f"Issued {report['level']} "
                    f"{field('period')} "
                    f"v{report['version_no']}"
                )
            )
        if path == "/periods/withdraw":
            store.withdraw_issued_period(
                int_field("report_id", "issued report id"),
                field("reason"),
                field("actor"),
            )
            return "/periods?msg=Issued+version+withdrawn"
        if path == "/projects/create":
            project = store.create_project(field("name"), field("actor"))
            return "/projects?msg=" + quote("Project created: " + project["name"])
        match = re.fullmatch(
            r"/projects/(\d+)/(rename|merge|unmerge|withdraw|restore)", path
        )
        if match:
            project_id = int(match.group(1))
            action = match.group(2)
            if action == "rename":
                store.rename_project(
                    project_id,
                    field("name"),
                    field("actor"),
                    reason=field("reason") or None,
                )
            elif action == "merge":
                store.merge_projects(
                    project_id,
                    int_field("into_id", "target project id"),
                    field("actor"),
                    field("reason"),
                )
            elif action == "unmerge":
                store.unmerge_project(project_id, field("actor"), field("reason"))
            elif action == "withdraw":
                store.withdraw_project(project_id, field("actor"), field("reason"))
            else:
                store.restore_project(project_id, field("actor"), field("reason"))
            return "/projects?msg=Project+updated"
        match = re.fullmatch(r"/batch/(\d+)/project", path)
        if match:
            answer = field("project_answer")
            if answer == "new":
                answer = "new:" + field("project_new_name")
            store.assign_batch_project(
                int(match.group(1)), answer, field("project_actor"), field("reason")
            )
            return f"/batch/{match.group(1)}?msg=Project+changed"
        if path == "/periods/archive":
            archive = store.archive_year(
                field("period"),
                field("folder"),
                retention_until=field("retention_until"),
                actor=field("actor"),
                note=field("note") or None,
            )
            return "/periods?msg=" + quote(
                f"Archived {archive['period']} "
                f"v{archive['version_no']} at {archive['path']} "
                f"and verified; retention until "
                f"{archive['retention_until']}"
            )
        match = re.fullmatch(r"/periods/archive/(\d+)/(verify|drill|retention)", path)
        if match:
            archive_id = int(match.group(1))
            action = match.group(2)
            if action == "verify":
                result = store.verify_archive(archive_id)
                if not result["ok"]:
                    raise StoreError(
                        "Archive NOT verified: " + "; ".join(result["errors"])
                    )
                return "/periods?msg=Archive+verified"
            if action == "drill":
                drilled = store.drill_archive(
                    archive_id, field("target_path"), field("actor")
                )
                if not drilled["ok"]:
                    raise StoreError(
                        "Restore drill failed: " + "; ".join(drilled["mismatches"])
                    )
                return "/periods?msg=" + quote(
                    "Restore drill ok: totals regenerated at " + drilled["target_path"]
                )
            store.change_archive_retention(
                archive_id, field("retention_until"), field("actor"), field("reason")
            )
            return "/periods?msg=Retention+changed"
        if path == "/periods/delete-year":
            tombstone = store.delete_year(
                field("period"),
                typed_period=field("typed_period"),
                reason=field("reason"),
                actor=field("actor"),
            )
            return "/periods?msg=" + quote(
                f"Fiscal year {tombstone['period']} deleted; "
                "tombstone recorded, retained shared: " + tombstone["retained_shared"]
            )
        return None
