"""Import, assignment, and batch record POST actions."""

import re
from urllib.parse import quote

from .store_common import typed_id
from .web_post_types import PostContext


class HandlerPostBatchesSetupMixin:
    def _post_batches_setup(self, ctx: PostContext) -> str | tuple[int, bytes] | None:
        if ctx.path == "/import":
            return ctx.app.do_import(ctx.fields, ctx.files)
        for handler in (
            self._post_batch_assign,
            self._post_batch_delivery_checklist,
            self._post_batch_client_feedback,
            self._post_batch_guideline_version,
            self._post_batch_review_sla,
        ):
            result = handler(ctx)
            if result is not None:
                return result
        return None

    def _post_batch_assign(self, ctx: PostContext) -> str | None:
        store = ctx.store
        path = ctx.path
        fields = ctx.fields
        field = ctx.field
        match = re.fullmatch(r"/batch/(\d+)/assign", path)
        if match:
            batch_id = int(match.group(1))
            labeler_ids = [
                typed_id(value, "labeler id")
                for value in fields.get("labeler_id") or []
            ]
            outcome = store.assign_batch(batch_id, labeler_ids, field("overlap_count"))
            msg = (
                f"Assignment done: {outcome['created']} new assignment(s); "
                f"overlap {outcome['overlap_count']} task(s) "
                f"({', '.join(outcome['overlap_items']) or 'none'})"
            )
            if outcome["unfilled"]:
                msg += "; could not double-label: " + ", ".join(outcome["unfilled"])
            if outcome.get("excluded_items"):
                msg += "; excluded task(s) got no assignments: " + ", ".join(
                    outcome["excluded_items"]
                )
            return f"/batch/{batch_id}?msg={quote(msg)}"
        return None

    def _post_batch_delivery_checklist(self, ctx: PostContext) -> str | None:
        store = ctx.store
        path = ctx.path
        field = ctx.field
        match = re.fullmatch(r"/batch/(\d+)/delivery-checklist", path)
        if match:
            batch_id = int(match.group(1))
            store.add_delivery_checklist_item(
                batch_id,
                field("item"),
                field("owner"),
                field("due_date"),
                field("state"),
                field("actor"),
                done_date=field("done_date") or None,
                done_by=field("done_by") or None,
            )
            return f"/batch/{batch_id}/delivery-checklist?msg=Item+declared"
        match = re.fullmatch(
            r"/batch/(\d+)/delivery-checklist/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            item_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_delivery_checklist_item(
                    batch_id,
                    item_id,
                    field("item"),
                    field("owner"),
                    field("due_date"),
                    field("state"),
                    field("reason"),
                    field("actor"),
                    done_date=field("done_date") or None,
                    done_by=field("done_by") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_delivery_checklist_item(
                    batch_id, item_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_delivery_checklist_item(
                    batch_id, item_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/delivery-checklist?msg=Item+{verb}"
        return None

    def _post_batch_client_feedback(self, ctx: PostContext) -> str | None:
        store = ctx.store
        path = ctx.path
        field = ctx.field
        match = re.fullmatch(r"/batch/(\d+)/client-feedback", path)
        if match:
            batch_id = int(match.group(1))
            store.add_client_feedback(
                batch_id,
                field("reference"),
                field("received_date"),
                field("summary"),
                field("severity"),
                field("state"),
                field("actor"),
                addressed_date=field("addressed_date") or None,
                addressed_by=field("addressed_by") or None,
                response=field("response") or None,
            )
            return f"/batch/{batch_id}/client-feedback?msg=Feedback+recorded"
        match = re.fullmatch(
            r"/batch/(\d+)/client-feedback/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            item_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_client_feedback(
                    batch_id,
                    item_id,
                    field("reference"),
                    field("received_date"),
                    field("summary"),
                    field("severity"),
                    field("state"),
                    field("reason"),
                    field("actor"),
                    addressed_date=field("addressed_date") or None,
                    addressed_by=field("addressed_by") or None,
                    response=field("response") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_client_feedback(
                    batch_id, item_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_client_feedback(
                    batch_id, item_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/client-feedback?msg=Feedback+{verb}"
        return None

    def _post_batch_guideline_version(self, ctx: PostContext) -> str | None:
        store = ctx.store
        path = ctx.path
        field = ctx.field
        match = re.fullmatch(r"/batch/(\d+)/guideline-version", path)
        if match:
            batch_id = int(match.group(1))
            store.add_guideline_version(
                batch_id,
                field("version"),
                field("effective_date"),
                field("summary"),
                field("actor"),
            )
            return f"/batch/{batch_id}/guideline-version?msg=Version+recorded"
        match = re.fullmatch(r"/batch/(\d+)/guideline-version/(\d+)/ack", path)
        if match:
            batch_id = int(match.group(1))
            store.add_guideline_ack(
                batch_id,
                int(match.group(2)),
                field("labeler_name"),
                field("state"),
                field("actor"),
                ack_date=field("ack_date") or None,
                note=field("note") or None,
            )
            return f"/batch/{batch_id}/guideline-version?msg=Acknowledgement+recorded"
        match = re.fullmatch(
            r"/batch/(\d+)/guideline-version/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            version_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_guideline_version(
                    batch_id,
                    version_id,
                    field("version"),
                    field("effective_date"),
                    field("summary"),
                    field("reason"),
                    field("actor"),
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_guideline_version(
                    batch_id, version_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_guideline_version(
                    batch_id, version_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/guideline-version?msg=Version+{verb}"
        match = re.fullmatch(
            r"/batch/(\d+)/guideline-version/ack/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            ack_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_guideline_ack(
                    batch_id,
                    ack_id,
                    field("labeler_name"),
                    field("state"),
                    field("reason"),
                    field("actor"),
                    ack_date=field("ack_date") or None,
                    note=field("note") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_guideline_ack(
                    batch_id, ack_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_guideline_ack(
                    batch_id, ack_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/guideline-version?msg=Acknowledgement+{verb}"
        return None

    def _post_batch_review_sla(self, ctx: PostContext) -> str | None:
        store = ctx.store
        path = ctx.path
        field = ctx.field
        match = re.fullmatch(r"/batch/(\d+)/review-sla/target", path)
        if match:
            batch_id = int(match.group(1))
            store.add_review_sla_target(
                batch_id,
                field("target_days"),
                field("basis"),
                field("decided_by"),
                field("effective_date"),
                field("actor"),
            )
            return f"/batch/{batch_id}/review-sla?msg=Target+declared"
        match = re.fullmatch(
            r"/batch/(\d+)/review-sla/target/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            target_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_review_sla_target(
                    batch_id,
                    target_id,
                    field("target_days"),
                    field("basis"),
                    field("decided_by"),
                    field("effective_date"),
                    field("reason"),
                    field("actor"),
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_review_sla_target(
                    batch_id, target_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_review_sla_target(
                    batch_id, target_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/review-sla?msg=Target+{verb}"
        match = re.fullmatch(r"/batch/(\d+)/review-sla/entry", path)
        if match:
            batch_id = int(match.group(1))
            store.add_review_sla_entry(
                batch_id,
                field("reference"),
                field("ready_date"),
                field("state"),
                field("reviewer"),
                field("actor"),
                reviewed_date=field("reviewed_date") or None,
                note=field("note") or None,
            )
            return f"/batch/{batch_id}/review-sla?msg=Packet+recorded"
        match = re.fullmatch(
            r"/batch/(\d+)/review-sla/entry/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_review_sla_entry(
                    batch_id,
                    entry_id,
                    field("reference"),
                    field("ready_date"),
                    field("state"),
                    field("reviewer"),
                    field("reason"),
                    field("actor"),
                    reviewed_date=field("reviewed_date") or None,
                    note=field("note") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_review_sla_entry(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_review_sla_entry(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/review-sla?msg=Packet+{verb}"
        return None
