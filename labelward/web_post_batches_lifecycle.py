"""Batch lifecycle, item, and assignment POST actions."""

import re
from urllib.parse import quote

from . import exporters
from .store_common import Annotation, StoreError
from .web_post_types import PostContext, checkbox


class HandlerPostBatchesLifecycleMixin:
    def _post_batches_lifecycle(
        self, ctx: PostContext
    ) -> str | tuple[int, bytes] | None:
        app = ctx.app
        store = ctx.store
        path = ctx.path
        fields = ctx.fields
        field = ctx.field
        need_batch = ctx.need_batch
        need_item = ctx.need_item
        need_assignment = ctx.need_assignment
        need_name = ctx.need_name
        match = re.fullmatch(r"/batch/(\d+)/rename", path)
        if match:
            need_batch(int(match.group(1)))
            need_name(field("name"), "batch name")
            store.rename_batch(int(match.group(1)), field("name"))
            return f"/batch/{match.group(1)}?msg=Batch+renamed"
        match = re.fullmatch(r"/batch/(\d+)/delete", path)
        if match:
            store.delete_batch(int(match.group(1)), field("confirm_name"))
            return "/?msg=Import+reversed%3A+batch+deleted"
        match = re.fullmatch(r"/batch/(\d+)/deliver", path)
        if match:
            batch_id = int(match.group(1))
            delivery = exporters.make_delivery(
                store,
                batch_id,
                field("format"),
                exclude_unfinished=checkbox(
                    fields, "exclude_unfinished", "exclude-unfinished confirmation"
                ),
                note=field("note") or None,
                created_by=field("created_by") or None,
                recorded_date=field("recorded_date") or None,
            )
            if delivery.get("already_done"):
                msg = (
                    f"Already done: delivery #{delivery['id']} "
                    f"({delivery['filename']}) already exists "
                    "unchanged; nothing new was created"
                )
                return f"/batch/{batch_id}/deliver?msg={quote(msg)}"
            msg = (
                f"Delivery #{delivery['id']} created: "
                f"{delivery['filename']} "
                f"({delivery['delivered_count']} delivered, "
                f"{delivery['excluded_count']} excluded)"
            )
            return f"/batch/{batch_id}/deliver?msg={quote(msg)}"
        match = re.fullmatch(r"/item/(\d+)/adjudicate", path)
        if match:
            item_id = int(match.group(1))
            item = need_item(item_id)
            state = store.item_state(item_id)
            if not state["adjudication"]:
                answers = state["active_submissions"]
                signatures = {
                    tuple(
                        sorted(
                            (
                                a["label"],
                                tuple(a.get("bbox") or ()),
                                a.get("coord"),
                            )
                            for a in sub["annotations"]
                        )
                    )
                    for sub in answers
                }
                if len(answers) < 2:
                    raise StoreError(
                        "Not saved: adjudication decides a "
                        "disagreement between labelers; this task "
                        f"has {len(answers)} finished label(s), so "
                        "there is no disagreement to adjudicate. "
                        "A single label is accepted with Accept "
                        "single-labeled; a task with no labels "
                        "waits for its labelers. Nothing was saved"
                    )
                if len(signatures) == 1:
                    raise StoreError(
                        "Not saved: the labelers agree on this "
                        "task, so its final is the agreed label "
                        "and adjudication cannot replace it. "
                        "Nothing was saved"
                    )
            batch = store.get_batch(item["batch_id"])
            if batch is None:
                raise StoreError(
                    f"batch {item['batch_id']} not found; nothing was saved"
                )
            if batch["task_type"] == "classification":
                if not field("final_label"):
                    raise StoreError("choose the final label")
                annotations: list[Annotation] = [
                    {
                        "label": field("final_label"),
                        "bbox": None,
                        "coord": None,
                    }
                ]
            else:
                annotations = app.parse_boxes(field("final_boxes"))
                for ann in annotations:
                    ann["coord"] = batch["box_coord"]
            adjudicated = store.adjudicate(
                item_id,
                annotations,
                field("reason"),
                field("adjudicator"),
                expected=field("expected") or None,
            )
            if adjudicated == "already_done":
                return (
                    f"/item/{item_id}?msg="
                    "Already+done%3A+this+exact+adjudication+"
                    "was+already+saved"
                )
            return f"/item/{item_id}?msg=Adjudication+saved"
        match = re.fullmatch(r"/item/(\d+)/undo-adjudication", path)
        if match:
            undone = store.undo_adjudication(int(match.group(1)), field("actor"))
            if not undone:
                return (
                    f"/item/{match.group(1)}?msg="
                    "Already+done%3A+adjudication+was+already+undone"
                )
            return f"/item/{match.group(1)}?msg=Adjudication+undone"
        match = re.fullmatch(r"/item/(\d+)/accept-single", path)
        if match:
            store.accept_single(
                int(match.group(1)),
                field("accepted_by"),
                field("reason"),
            )
            return f"/item/{match.group(1)}?msg=Single+label+accepted+as+final"
        match = re.fullmatch(r"/item/(\d+)/undo-accept-single", path)
        if match:
            store.undo_accept_single(int(match.group(1)), field("actor"))
            return f"/item/{match.group(1)}?msg=Acceptance+undone"
        match = re.fullmatch(r"/item/(\d+)/correct-final(/preview)?", path)
        if match:
            item_id = int(match.group(1))
            item = need_item(item_id)
            batch = store.get_batch(item["batch_id"])
            if batch is None:
                raise StoreError(
                    f"batch {item['batch_id']} not found; nothing was saved"
                )
            if batch["task_type"] == "classification":
                if not field("final_label"):
                    raise StoreError("choose the corrected final label")
                annotations = [
                    {
                        "label": field("final_label"),
                        "bbox": None,
                        "coord": None,
                    }
                ]
                confirm_fields = {"final_label": field("final_label")}
            else:
                annotations = app.parse_boxes(field("final_boxes"))
                for ann in annotations:
                    ann["coord"] = batch["box_coord"]
                confirm_fields = {"final_boxes": field("final_boxes")}
            confirm_fields.update(
                {
                    "new_fact": field("new_fact"),
                    "reason": field("reason"),
                    "corrected_by": field("corrected_by"),
                    "recorded_date": field("recorded_date"),
                }
            )
            if match.group(2):
                preview = exporters.preview_final_correction(
                    store,
                    item_id,
                    annotations,
                    field("new_fact"),
                    field("reason"),
                    field("corrected_by"),
                )
                return (200, app.correction_preview_page(preview, confirm_fields))
            correction = exporters.correct_final(
                store,
                item_id,
                annotations,
                field("new_fact"),
                field("reason"),
                field("corrected_by"),
                recorded_date=field("recorded_date") or None,
            )
            msg = (
                f"Final corrected: delivery version "
                f"{correction['version_no']} created beside frozen "
                f"version {correction['previous_version_no']}"
            )
            return f"/item/{item_id}?msg={quote(msg)}"
        match = re.fullmatch(r"/final-correction/(\d+)/withdraw", path)
        if match:
            correction = exporters.withdraw_final_correction(
                store, int(match.group(1)), field("reason"), field("actor")
            )
            msg = (
                f"Correction withdrawn: version "
                f"{correction['previous_version_no']} is current "
                f"again, version {correction['version_no']} stays "
                "on record withdrawn"
            )
            return f"/item/{correction['item_id']}?msg={quote(msg)}"
        match = re.fullmatch(r"/assignment/(\d+)/submit", path)
        if match:
            assignment_id = int(match.group(1))
            assignment = need_assignment(assignment_id)
            if assignment["task_type"] == "classification":
                if not field("label"):
                    raise StoreError("choose a label; an empty label is not submitted")
                annotations = [
                    {
                        "label": field("label"),
                        "bbox": None,
                        "coord": None,
                    }
                ]
            else:
                annotations = app.parse_boxes(field("boxes"))
                for ann in annotations:
                    ann["coord"] = assignment["box_coord"]
            store.submit(
                assignment_id, annotations, recorded_date=field("recorded_date") or None
            )
            return f"/labeler/{assignment['labeler_id']}?msg=Label+submitted"
        match = re.fullmatch(r"/assignment/(\d+)/rework", path)
        if match:
            assignment = need_assignment(int(match.group(1)))
            store.request_rework(
                int(match.group(1)),
                field("reason"),
                field("requested_by"),
                recorded_date=field("recorded_date") or None,
            )
            return f"/item/{assignment['item_id']}?msg=Sent+back+for+rework"
        match = re.fullmatch(r"/assignment/(\d+)/recall-rework", path)
        if match:
            assignment = need_assignment(int(match.group(1)))
            store.recall_rework(
                int(match.group(1)),
                field("actor"),
                recorded_date=field("recorded_date") or None,
            )
            return f"/item/{assignment['item_id']}?msg=Send-back+recalled"
        match = re.fullmatch(r"/assignment/(\d+)/remove", path)
        if match:
            assignment = need_assignment(int(match.group(1)))
            store.remove_assignment(int(match.group(1)))
            return f"/batch/{assignment['batch_id']}?msg=Pending+assignment+removed"
        return None
