"""Archive, review-queue, and quality POST actions for a batch."""

import re
from urllib.parse import quote

from .store_common import typed_id
from .web_post_types import PostContext


class HandlerPostBatchesQualityMixin:
    def _post_batches_quality(self, ctx: PostContext) -> str | tuple[int, bytes] | None:
        store = ctx.store
        path = ctx.path
        field = ctx.field
        need_batch = ctx.need_batch
        match = re.fullmatch(r"/batch/(\d+)/archive(/restore)?", path)
        if match:
            batch_id = int(match.group(1))
            need_batch(batch_id)
            if match.group(2):
                store.restore_batch(batch_id, field("actor"), field("reason"))
                msg = "Batch restored; work can resume"
            else:
                store.archive_batch(batch_id, field("actor"), field("reason"))
                msg = "Batch archived read-only"
            return f"/batch/{batch_id}/archive?msg={quote(msg)}"
        match = re.fullmatch(r"/batch/(\d+)/rework-queue", path)
        if match:
            batch_id = int(match.group(1))
            store.add_rework_queue_item(
                batch_id,
                typed_id(field("item_id"), "task id"),
                field("assignee"),
                field("assigned_date"),
                field("note"),
                field("state"),
                field("actor"),
                done_date=field("done_date") or None,
                done_by=field("done_by") or None,
                done_note=field("done_note") or None,
            )
            return f"/batch/{batch_id}/rework-queue?msg=Rework+assigned"
        match = re.fullmatch(
            r"/batch/(\d+)/rework-queue/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_rework_queue_item(
                    batch_id,
                    entry_id,
                    typed_id(field("item_id"), "task id"),
                    field("assignee"),
                    field("assigned_date"),
                    field("note"),
                    field("state"),
                    field("reason"),
                    field("actor"),
                    done_date=field("done_date") or None,
                    done_by=field("done_by") or None,
                    done_note=field("done_note") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_rework_queue_item(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_rework_queue_item(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/rework-queue?msg=Rework+{verb}"
        match = re.fullmatch(r"/batch/(\d+)/span-review", path)
        if match:
            batch_id = int(match.group(1))
            store.add_span_review_item(
                batch_id,
                typed_id(field("item_id"), "task id"),
                field("reviewer"),
                field("assigned_date"),
                field("note"),
                field("state"),
                field("actor"),
                done_date=field("done_date") or None,
                done_by=field("done_by") or None,
                done_note=field("done_note") or None,
            )
            return f"/batch/{batch_id}/span-review?msg=Span+review+assigned"
        match = re.fullmatch(
            r"/batch/(\d+)/span-review/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_span_review_item(
                    batch_id,
                    entry_id,
                    typed_id(field("item_id"), "task id"),
                    field("reviewer"),
                    field("assigned_date"),
                    field("note"),
                    field("state"),
                    field("reason"),
                    field("actor"),
                    done_date=field("done_date") or None,
                    done_by=field("done_by") or None,
                    done_note=field("done_note") or None,
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_span_review_item(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_span_review_item(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/span-review?msg=Span+review+{verb}"
        match = re.fullmatch(r"/batch/(\d+)/calibration", path)
        if match:
            batch_id = int(match.group(1))
            store.add_calibration_entry(
                batch_id,
                field("session_ref"),
                field("session_date"),
                field("facilitator"),
                typed_id(field("item_id"), "task id"),
                field("outcome"),
                field("agreed_label") or None,
                field("note"),
                field("actor"),
            )
            return f"/batch/{batch_id}/calibration?msg=Calibration+recorded"
        match = re.fullmatch(
            r"/batch/(\d+)/calibration/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_calibration_entry(
                    batch_id,
                    entry_id,
                    field("session_ref"),
                    field("session_date"),
                    field("facilitator"),
                    typed_id(field("item_id"), "task id"),
                    field("outcome"),
                    field("agreed_label") or None,
                    field("note"),
                    field("reason"),
                    field("actor"),
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_calibration_entry(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_calibration_entry(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/calibration?msg=Calibration+{verb}"
        match = re.fullmatch(r"/batch/(\d+)/quality-gate", path)
        if match:
            batch_id = int(match.group(1))
            store.add_quality_gate(
                batch_id, field("basis"), field("threshold"), field("actor")
            )
            return f"/batch/{batch_id}/quality-gate?msg=Quality+gate+set"
        match = re.fullmatch(
            r"/batch/(\d+)/quality-gate/(\d+)/(correct|withdraw|restore)",
            path,
        )
        if match:
            batch_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_quality_gate(
                    batch_id,
                    entry_id,
                    field("basis"),
                    field("threshold"),
                    field("reason"),
                    field("actor"),
                )
                verb = "corrected"
            elif match.group(3) == "withdraw":
                store.withdraw_quality_gate(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "withdrawn"
            else:
                store.restore_quality_gate(
                    batch_id, entry_id, field("reason"), field("actor")
                )
                verb = "restored"
            return f"/batch/{batch_id}/quality-gate?msg=Quality+gate+{verb}"
        match = re.fullmatch(r"/batch/(\d+)/quality-bar", path)
        if match:
            need_batch(int(match.group(1)))
            store.set_quality_bar(
                int(match.group(1)), field("percent"), field("set_by")
            )
            return f"/batch/{match.group(1)}?msg=Quality+bar+set"
        match = re.fullmatch(r"/batch/(\d+)/clear-quality-bar", path)
        if match:
            store.clear_quality_bar(int(match.group(1)), field("actor"))
            return f"/batch/{match.group(1)}?msg=Quality+bar+cleared"
        match = re.fullmatch(r"/batch/(\d+)/send-back-below-bar", path)
        if match:
            need_batch(int(match.group(1)))
            sent = store.send_back_below_bar(
                int(match.group(1)),
                field("reason"),
                field("requested_by"),
                recorded_date=field("recorded_date") or None,
            )
            msg = (
                f"Sent back {len(sent)} task(s): "
                + ", ".join(f"{s['external_id']} ({s['labeler']})" for s in sent)
                if sent
                else "No labeler is below the bar with wrong work to send back"
            )
            return f"/batch/{match.group(1)}?msg={quote(msg)}"
        match = re.fullmatch(r"/batch/(\d+)/accept-singles", path)
        if match:
            accepted = store.accept_all_singles(
                int(match.group(1)),
                field("accepted_by"),
                field("reason"),
            )
            msg = (
                f"Accepted single-labeled task(s): {', '.join(accepted)}"
                if accepted
                else "No finished single-labeled tasks to accept"
            )
            return f"/batch/{match.group(1)}?msg={quote(msg)}"
        return None
