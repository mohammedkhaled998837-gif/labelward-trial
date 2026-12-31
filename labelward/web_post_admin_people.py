"""Labeler and wage POST actions."""

import re
from urllib.parse import quote

from .web_post_types import PostContext


class HandlerPostAdminPeopleMixin:
    def _post_admin_labelers_wages(
        self, ctx: PostContext
    ) -> str | tuple[int, bytes] | None:
        (
            store,
            path,
            field,
            need_batch,
            need_assignment,
            need_labeler,
            need_name,
            int_field,
        ) = (
            ctx.store,
            ctx.path,
            ctx.field,
            ctx.need_batch,
            ctx.need_assignment,
            ctx.need_labeler,
            ctx.need_name,
            ctx.int_field,
        )
        if path == "/labelers":
            labeler, created = store.add_labeler(
                field("name"), joined_date=field("joined_date") or None
            )
            message = (
                "Labeler added: " + labeler["name"]
                if created
                else "Labeler already exists: " + labeler["name"]
            )
            return f"/labelers?msg={quote(message)}"
        if path == "/labelers/swap":
            store.swap_labeler_names(
                int_field("first_id", "first labeler id"),
                int_field("second_id", "second labeler id"),
                field("actor") or None,
            )
            return "/labelers?msg=Names+swapped"
        if path == "/labelers/merge":
            merge_id = store.merge_labelers(
                int_field("keep_id", "kept labeler id"),
                int_field("merged_id", "merged labeler id"),
                field("actor") or None,
            )
            return f"/labelers?msg=Labelers+merged+(merge+%23{merge_id})"
        match = re.fullmatch(r"/labelers/merge/(\d+)/undo", path)
        if match:
            done = store.undo_merge_labelers(
                int(match.group(1)), field("actor") or None
            )
            return "/labelers?msg=" + (
                "Merge+undone" if done else "Merge+already+undone"
            )
        if path == "/labelers/remove":
            labeler_id = int_field("labeler_id", "labeler id")
            need_labeler(labeler_id)
            store.remove_labeler(labeler_id)
            return "/labelers?msg=Labeler+removed"
        match = re.fullmatch(r"/batch/(\d+)/labels/(add|remove|rename)", path)
        if match:
            batch_id = int(match.group(1))
            need_batch(batch_id)
            action = match.group(2)
            if action == "add":
                store.add_label(batch_id, field("label"), field("actor") or None)
            elif action == "remove":
                store.remove_label(batch_id, field("label"), field("actor") or None)
            else:
                store.rename_label(
                    batch_id,
                    field("old_label"),
                    field("new_label"),
                    field("actor") or None,
                )
            return f"/batch/{batch_id}?msg=Label+set+updated"
        match = re.fullmatch(r"/item/(\d+)/(exclude|unexclude)", path)
        if match:
            item_id = int(match.group(1))
            if match.group(2) == "exclude":
                store.exclude_item(item_id, field("reason"), field("excluded_by"))
                return f"/item/{item_id}?msg=Task+excluded+from+delivery"
            done = store.unexclude_item(item_id, field("actor") or None)
            return f"/item/{item_id}?msg=" + (
                "Exclusion+undone" if done else "Task+was+not+excluded"
            )
        match = re.fullmatch(
            r"/assignment/(\d+)/(withdraw|reassign|edit-rework-note)", path
        )
        if match:
            assignment_id = int(match.group(1))
            assignment = need_assignment(assignment_id)
            action = match.group(2)
            if action == "withdraw":
                done = store.withdraw_label(assignment_id, field("actor") or None)
                return f"/labeler/{assignment['labeler_id']}?msg=" + (
                    "Label+withdrawn" if done else "Nothing+to+withdraw"
                )
            if action == "reassign":
                store.reassign_assignment(
                    assignment_id,
                    int_field("labeler_id", "labeler id"),
                    field("actor") or None,
                )
                return f"/item/{assignment['item_id']}?msg=Assignment+reassigned"
            store.edit_rework_note(assignment_id, field("note"), field("actor") or None)
            return f"/item/{assignment['item_id']}?msg=Rework+note+edited"
        match = re.fullmatch(r"/labelers/(\d+)/rename", path)
        if match:
            need_labeler(int(match.group(1)))
            need_name(field("name"), "labeler name")
            store.rename_labeler(int(match.group(1)), field("name"))
            return "/labelers?msg=Labeler+renamed"
        match = re.fullmatch(r"/labelers/(\d+)/joined-date", path)
        if match:
            need_labeler(int(match.group(1)))
            store.correct_joined_date(int(match.group(1)), field("joined_date"))
            return "/labelers?msg=Joined+date+corrected"
        match = re.fullmatch(r"/labelers/(\d+)/left-date", path)
        if match:
            need_labeler(int(match.group(1)))
            store.correct_left_date(int(match.group(1)), field("left_date"))
            return "/labelers?msg=Left+date+corrected"
        match = re.fullmatch(r"/labelers/(\d+)/(left|reactivate)", path)
        if match:
            if match.group(2) == "left":
                store.mark_labeler_left(
                    int(match.group(1)),
                    field("reason"),
                    field("recorded_by"),
                    left_date=field("left_date") or None,
                )
                return "/labelers?msg=Labeler+recorded+as+left"
            store.reactivate_labeler(
                int(match.group(1)), field("reason"), field("recorded_by")
            )
            return "/labelers?msg=Labeler+active+again"
        if path == "/wages":
            statement_id = store.create_wage_statement(
                field("period_start"),
                field("period_end"),
                field("currency"),
                field("decimal_places"),
                created_by=field("created_by"),
            )
            return f"/wages/{statement_id}?msg=Statement+created"
        match = re.fullmatch(r"/wages/(\d+)/entries", path)
        if match:
            statement_id = int(match.group(1))
            labeler_id = int_field("labeler_id", "labeler id")
            need_labeler(labeler_id)
            store.add_wage_entry(
                statement_id,
                labeler_id,
                field("hours"),
                field("hourly_rate"),
                recorded_by=field("recorded_by"),
                confirm_duplicate_period=bool(field("confirm_duplicate_period")),
                duplicate_period_reason=field("duplicate_period_reason"),
            )
            return f"/wages/{statement_id}?msg=Entry+added"
        match = re.fullmatch(
            r"/wages/(\d+)/entries/(\d+)/(correct|cancel|restore)", path
        )
        if match:
            statement_id = int(match.group(1))
            entry_id = int(match.group(2))
            if match.group(3) == "correct":
                store.correct_wage_entry(
                    statement_id,
                    entry_id,
                    field("hours"),
                    field("hourly_rate"),
                    reason=field("reason"),
                    actor=field("actor"),
                    expected_hours=field("expected_hours") or None,
                    expected_hourly_rate=field("expected_hourly_rate") or None,
                )
                return f"/wages/{statement_id}?msg=Entry+corrected"
            if match.group(3) == "cancel":
                store.cancel_wage_entry(
                    statement_id,
                    entry_id,
                    reason=field("reason"),
                    actor=field("actor"),
                )
                return f"/wages/{statement_id}?msg=Entry+cancelled"
            store.restore_wage_entry(
                statement_id,
                entry_id,
                reason=field("reason"),
                actor=field("actor"),
            )
            return f"/wages/{statement_id}?msg=Entry+restored"
        match = re.fullmatch(r"/wages/(\d+)/(cancel|restore)", path)
        if match:
            statement_id = int(match.group(1))
            if match.group(2) == "cancel":
                store.cancel_wage_statement(
                    statement_id,
                    reason=field("reason"),
                    actor=field("actor"),
                )
                return f"/wages/{statement_id}?msg=Statement+cancelled"
            store.restore_wage_statement(
                statement_id,
                reason=field("reason"),
                actor=field("actor"),
            )
            return f"/wages/{statement_id}?msg=Statement+restored"
        match = re.fullmatch(r"/wages/(\d+)/payout", path)
        if match:
            payout_id = store.create_payout_batch(
                int(match.group(1)),
                field("reference"),
                field("method"),
                field("created_by"),
            )
            return f"/payout/{payout_id}?msg=Payout+batch+created"
        match = re.fullmatch(r"/payout/(\d+)/lines/(\d+)/(paid|pending)", path)
        if match:
            payout_id = int(match.group(1))
            line_id = int(match.group(2))
            if match.group(3) == "paid":
                store.mark_payout_paid(
                    payout_id,
                    line_id,
                    field("paid_on"),
                    field("paid_by"),
                    field("payment_reference"),
                )
                return f"/payout/{payout_id}?msg=Line+marked+paid"
            store.mark_payout_pending(
                payout_id,
                line_id,
                reason=field("reason"),
                actor=field("actor"),
                returned_on=field("returned_on"),
            )
            return f"/payout/{payout_id}?msg=Line+pending+again"
        match = re.fullmatch(r"/payout/(\d+)/(cancel|restore)", path)
        if match:
            payout_id = int(match.group(1))
            if match.group(2) == "cancel":
                store.cancel_payout_batch(
                    payout_id, reason=field("reason"), actor=field("actor")
                )
                return f"/payout/{payout_id}?msg=Payout+batch+cancelled"
            store.restore_payout_batch(
                payout_id, reason=field("reason"), actor=field("actor")
            )
            return f"/payout/{payout_id}?msg=Payout+batch+restored"
        return None
