"""Quiz, handover, and item-note POST actions."""

import re
from collections.abc import Callable

from .store_common import StoreError, typed_id
from .web_post_types import PostContext


class HandlerPostAdminOpsMixin:
    def _post_admin_quiz_handover_notes(
        self, ctx: PostContext
    ) -> str | tuple[int, bytes] | None:
        (
            store,
            path,
            fields,
            field,
            need_labeler,
            int_field,
        ) = (
            ctx.store,
            ctx.path,
            ctx.fields,
            ctx.field,
            ctx.need_labeler,
            ctx.int_field,
        )
        if path == "/quiz":
            quiz_id = store.create_quiz(
                field("title"),
                field("pass_mark_percent"),
                created_by=field("created_by"),
            )
            return f"/quiz/{quiz_id}?msg=Quiz+created"
        match = re.fullmatch(r"/quiz/(\d+)/questions", path)
        if match:
            quiz_id = int(match.group(1))
            store.add_quiz_question(
                quiz_id,
                field("prompt"),
                field("expected_answer"),
                created_by=field("created_by"),
            )
            return f"/quiz/{quiz_id}?msg=Question+added"
        match = re.fullmatch(r"/quiz/(\d+)/attempts", path)
        if match:
            quiz_id = int(match.group(1))
            labeler_id = int_field("labeler_id", "labeler id")
            need_labeler(labeler_id)
            answers: dict[int, str] = {}
            for name in fields:
                if not re.fullmatch(r"answer_\d+", name):
                    continue
                question_id = typed_id(name.removeprefix("answer_"), "quiz question id")
                if question_id in answers and answers[question_id] != field(name):
                    raise StoreError(
                        f"the answer to question {question_id} arrived "
                        "more than once under different field spellings, "
                        "so it is not clear which answer was meant; "
                        "nothing was saved"
                    )
                answers[question_id] = field(name)
            store.record_quiz_attempt(
                quiz_id,
                labeler_id,
                answers,
                recorded_by=field("recorded_by"),
            )
            return f"/quiz/{quiz_id}?msg=Attempt+scored"
        match = re.fullmatch(
            r"/quiz/(\d+)/(questions|attempts)/(\d+)/(withdraw|restore)", path
        )
        if match:
            quiz_id = int(match.group(1))
            child_id = int(match.group(3))
            withdraw = match.group(4) == "withdraw"
            if match.group(2) == "questions":
                quiz_child_action: Callable[[int, int, str, str], None] = (
                    store.withdraw_quiz_question
                    if withdraw
                    else store.restore_quiz_question
                )
                noun = "Question"
            else:
                quiz_child_action = (
                    store.withdraw_quiz_attempt
                    if withdraw
                    else store.restore_quiz_attempt
                )
                noun = "Attempt"
            quiz_child_action(quiz_id, child_id, field("reason"), field("actor"))
            verb = "withdrawn" if withdraw else "restored"
            return f"/quiz/{quiz_id}?msg={noun}+{verb}"
        match = re.fullmatch(r"/quiz/(\d+)/(withdraw|restore)", path)
        if match:
            quiz_id = int(match.group(1))
            if match.group(2) == "withdraw":
                store.withdraw_quiz(quiz_id, field("reason"), field("actor"))
                return f"/quiz/{quiz_id}?msg=Quiz+withdrawn"
            store.restore_quiz(quiz_id, field("reason"), field("actor"))
            return f"/quiz/{quiz_id}?msg=Quiz+restored"
        if path == "/handover":
            handover_id = store.create_handover(
                field("shift_label"),
                from_name=field("from_name"),
                to_name=field("to_name"),
                note=field("note"),
                created_by=field("created_by"),
            )
            return f"/handover/{handover_id}?msg=Handover+created"
        match = re.fullmatch(r"/handover/(\d+)/items", path)
        if match:
            handover_id = int(match.group(1))
            store.add_handover_item(
                handover_id,
                field("item_text"),
                owner=field("owner"),
                created_by=field("created_by"),
            )
            return f"/handover/{handover_id}?msg=Item+added"
        match = re.fullmatch(r"/handover/(\d+)/acknowledge", path)
        if match:
            handover_id = int(match.group(1))
            store.acknowledge_handover(handover_id, actor=field("actor"))
            return f"/handover/{handover_id}?msg=Handover+acknowledged"
        match = re.fullmatch(
            r"/handover/(\d+)/items/(\d+)/(close|reopen|withdraw|restore)",
            path,
        )
        if match:
            handover_id = int(match.group(1))
            item_id = int(match.group(2))
            handover_item_action = match.group(3)
            if handover_item_action == "close":
                store.close_handover_item(handover_id, item_id, actor=field("actor"))
            elif handover_item_action == "reopen":
                store.reopen_handover_item(
                    handover_id,
                    item_id,
                    reason=field("reason"),
                    actor=field("actor"),
                )
            elif handover_item_action == "withdraw":
                store.withdraw_handover_item(
                    handover_id, item_id, field("reason"), field("actor")
                )
            else:
                store.restore_handover_item(
                    handover_id, item_id, field("reason"), field("actor")
                )
            return f"/handover/{handover_id}?msg=Item+{handover_item_action}d"
        match = re.fullmatch(r"/handover/(\d+)/(withdraw|restore)", path)
        if match:
            handover_id = int(match.group(1))
            if match.group(2) == "withdraw":
                store.withdraw_handover(handover_id, field("reason"), field("actor"))
                return f"/handover/{handover_id}?msg=Handover+withdrawn"
            store.restore_handover(handover_id, field("reason"), field("actor"))
            return f"/handover/{handover_id}?msg=Handover+restored"
        if path == "/item-notes":
            store.add_item_note(
                int_field("batch_id", "batch"),
                field("external_id"),
                field("labeler_name"),
                field("kind"),
                field("note_text"),
            )
            return "/item-notes?msg=Note+written"
        match = re.fullmatch(
            r"/item-notes/(\d+)/(answer|reopen|withdraw|restore)", path
        )
        if match:
            note_id = int(match.group(1))
            note_action = match.group(2)
            if note_action == "answer":
                store.answer_item_note(note_id, field("answer"), field("answered_by"))
            elif note_action == "reopen":
                store.reopen_item_note(note_id, field("reason"), field("actor"))
            elif note_action == "withdraw":
                store.withdraw_item_note(note_id, field("reason"), field("actor"))
            else:
                store.restore_item_note(note_id, field("reason"), field("actor"))
            return f"/item-notes?msg=Note+{note_action}ed"
        return None
