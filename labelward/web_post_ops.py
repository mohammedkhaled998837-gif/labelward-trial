"""Instruction/error/training/backup POST actions; behavior unchanged."""

import re
from urllib.parse import quote

from .store_common import StoreError, check_no_control_chars, typed_id
from .web_post_types import PostContext, checkbox


class HandlerPostOpsMixin:
    def _post_ops(self, ctx: PostContext) -> str | tuple[int, bytes] | None:
        store, path, fields, field, int_field = (
            ctx.store,
            ctx.path,
            ctx.fields,
            ctx.field,
            ctx.int_field,
        )

        def optional_id(name: str, what: str) -> int | None:
            # Presence as typed: stripped truthiness would read a
            # control-only value as absent and save without the
            # batch/version something was typed for.
            values = fields.get(name) or []
            if not values:
                return None
            check_no_control_chars(values[0], what)
            if not values[0].strip(" \t"):
                return None
            return int_field(name, what)

        if path == "/instructions":
            labels = [x.strip() for x in field("label_set").split(",") if x.strip()]
            store.create_instruction_set(
                field("name"), labels, field("text"), field("created_by")
            )
            return "/instructions?msg=Instruction+set+created"
        match = re.fullmatch(r"/instructions/(\d+)/version", path)
        if match:
            store.add_instruction_version(
                int(match.group(1)), field("text"), field("reason"), field("created_by")
            )
            return "/instructions?msg=Upcoming+version+added"
        match = re.fullmatch(r"/instructions/version/(\d+)/(activate|withdraw)", path)
        if match:
            if match.group(2) == "activate":
                store.activate_instruction_version(
                    int(match.group(1)),
                    field("actor"),
                    activated_date=field("activated_date") or None,
                )
                return "/instructions?msg=Version+in+force"
            store.withdraw_instruction_version(
                int(match.group(1)), field("actor"), field("reason")
            )
            return "/instructions?msg=Version+withdrawn"
        match = re.fullmatch(r"/batch/(\d+)/instructions", path)
        if match:
            typed_version = (fields.get("version_id") or [""])[0]
            check_no_control_chars(typed_version, "instruction version id")
            raw_version = typed_version.strip(" \t")
            # isdigit() alone accepts characters int() rejects
            # (e.g. a superscript two), and a version_id with
            # thousands of digits overflows int conversion and
            # the database id range; refuse both by name.
            digits = raw_version.lstrip("0")
            if (
                not (raw_version.isascii() and raw_version.isdigit())
                or len(digits) > 19
                or (len(digits) == 19 and digits > "9223372036854775807")
            ):
                raise StoreError(
                    "choose an instruction version (version_id "
                    "is blank or not a version number); nothing "
                    "was attached"
                )
            store.attach_instructions(
                int(match.group(1)),
                # Leading zeros are padding, not size: convert the
                # significant digits the check above already bounded,
                # never the thousands of typed zeros.
                int(digits or "0"),
                field("actor"),
                field("reason") or None,
            )
            return f"/batch/{match.group(1)}?msg=Instructions+attached"
        match = re.fullmatch(r"/batch/(\d+)/instructions/detach", path)
        if match:
            store.detach_instructions(
                int(match.group(1)), field("actor"), field("reason")
            )
            return f"/batch/{match.group(1)}?msg=Instructions+detached"
        if path == "/errors/categories":
            store.add_cause_category(field("name"), field("created_by"))
            return "/errors?msg=Cause+category+added"
        match = re.fullmatch(r"/errors/categories/(\d+)/(rename|remove)", path)
        if match:
            if match.group(2) == "rename":
                store.rename_cause_category(
                    int(match.group(1)), field("name"), field("actor")
                )
                return "/errors?msg=Category+renamed"
            store.remove_cause_category(int(match.group(1)), field("actor"))
            return "/errors?msg=Category+removed"
        if path in ("/errors/cause", "/errors/cause/clear"):
            args = (
                int_field("labeler_id", "labeler id"),
                field("chose"),
                field("final"),
                optional_id("instruction_version_id", "instruction version id"),
            )
            if path == "/errors/cause":
                store.set_pattern_cause(
                    *args, int_field("cause_id", "cause id"), field("actor")
                )
                return "/errors?msg=Cause+recorded"
            store.clear_pattern_cause(*args, field("actor"))
            return "/errors?msg=Cause+cleared"
        if path == "/training":
            session = store.create_training_session(
                int_field("labeler_id", "labeler id"),
                field("name"),
                field("bar_name"),
                field("bar_percent"),
                field("created_by"),
                batch_id=optional_id("batch_id", "batch id"),
                confirm_zero_bar=checkbox(
                    fields, "confirm_zero_bar", "zero-bar confirmation"
                ),
                recorded_date=field("recorded_date") or None,
            )
            return f"/training/{session['id']}?msg=Training+created"
        match = re.fullmatch(r"/training/exercise/(\d+)/(answer|withdraw|remove)", path)
        if match:
            exercise_id = int(match.group(1))
            if match.group(2) == "answer":
                session = store.answer_training_exercise(
                    exercise_id, field("label"), field("actor")
                )
            elif match.group(2) == "withdraw":
                session = store.withdraw_training_answer(exercise_id, field("actor"))
            else:
                session = store.remove_training_exercise(
                    exercise_id, field("actor"), field("reason")
                )
            return f"/training/{session['id']}?msg=Training+updated"
        match = re.fullmatch(
            r"/training/(\d+)/(attendance|complete|cancel|reopen|bar)", path
        )
        if match:
            session_id = int(match.group(1))
            action = match.group(2)
            if action == "attendance":
                store.mark_training_attendance(session_id, field("recorded_by"))
            elif action == "complete":
                store.complete_training_session(session_id, field("actor"))
            elif action == "cancel":
                store.cancel_training_session(
                    session_id, field("actor"), field("reason")
                )
            elif action == "reopen":
                store.reopen_training_session(
                    session_id, field("actor"), reason=field("reason")
                )
            else:
                store.correct_training_bar(
                    session_id,
                    field("bar_name"),
                    field("bar_percent"),
                    field("reason"),
                    field("actor"),
                )
            return f"/training/{session_id}?msg=Training+updated"
        match = re.fullmatch(r"/batch/(\d+)/review-sample", path)
        if match:
            batch_id = int(match.group(1))
            store.draw_review_sample(
                batch_id,
                field("size"),
                field("seed"),
                field("confidence"),
                field("drawn_by"),
            )
            return f"/batch/{batch_id}/review-sample?msg=Review+sample+drawn"
        match = re.fullmatch(
            r"/batch/(\d+)/review-sample/(\d+)/(verdict|verdict/clear|cancel|restore)",
            path,
        )
        if match:
            batch_id, sample_id = int(match.group(1)), int(match.group(2))
            action = match.group(3)
            if action == "verdict":
                store.record_review_verdict(
                    batch_id,
                    sample_id,
                    int_field("item_id", "task id"),
                    field("verdict"),
                    field("reviewer"),
                    field("note"),
                )
            elif action == "verdict/clear":
                store.clear_review_verdict(
                    batch_id,
                    sample_id,
                    int_field("item_id", "task id"),
                    field("actor"),
                )
            elif action == "cancel":
                store.set_review_sample_status(
                    batch_id, sample_id, "cancelled", field("actor"), field("reason")
                )
            else:
                store.set_review_sample_status(
                    batch_id, sample_id, "active", field("actor"), ""
                )
            return f"/batch/{batch_id}/review-sample?msg=Review+sample+updated"
        if path == "/backup":
            manifest = store.create_backup(
                field("folder"), created_by=field("created_by") or None
            )
            counts = ", ".join(f"{k} {v}" for k, v in manifest["counts"].items())
            msg = (
                f"Backup created: {manifest['backup_path']} "
                f"({counts}; SHA-256 {manifest['sha256']}; "
                f"manifest {manifest['manifest_path']})"
            )
            return "/backup?folder=" + quote(field("folder")) + "&msg=" + quote(msg)
        if path == "/backup/verify":
            result = store.verify_backup(field("backup_path"))
            if not result["ok"]:
                raise StoreError("Backup NOT verified: " + "; ".join(result["errors"]))
            counts = ", ".join(f"{k} {v}" for k, v in result["counts"].items())
            msg = (
                f"Backup verified: {field('backup_path')} "
                f"({counts}; schema {result['schema_version']}; "
                f"SHA-256 {result['sha256']})"
            )
            return "/backup?msg=" + quote(msg)
        if path == "/backup/restore":
            restored = store.restore_backup(
                field("backup_path"),
                field("target_path") or None,
                confirm_overwrite=checkbox(
                    fields, "confirm_overwrite", "overwrite confirmation"
                ),
                actor=field("actor") or None,
            )
            counts = ", ".join(f"{k} {v}" for k, v in restored["counts"].items())
            msg = (
                f"Backup restored to separate copy: "
                f"{restored['target_path']} ({counts}). The live "
                "database was not touched; point LABELWARD_DB "
                "at the copy to use it, and point back to undo."
                + (
                    f" Pre-restore snapshot: {restored['pre_restore_snapshot']}"
                    if restored.get("pre_restore_snapshot")
                    else ""
                )
            )
            return "/backup?msg=" + quote(msg)
        match = re.fullmatch(r"/batch/(\d+)/gold/add", path)
        if match:
            store.add_gold_task(
                int(match.group(1)),
                field("external_id"),
                field("text"),
                field("expected_label"),
                field("actor"),
            )
            return f"/batch/{match.group(1)}/gold?msg=Gold+task+added"
        match = re.fullmatch(r"/batch/(\d+)/gold/import", path)
        if match:
            uploaded = ctx.files.get("gold_file")
            if uploaded is None:
                raise StoreError("choose a gold CSV file; 0 gold tasks imported")
            gold_result = store.import_gold_csv(
                int(match.group(1)), uploaded[1], field("actor")
            )
            return (
                f"/batch/{match.group(1)}/gold?msg="
                f"{gold_result['added']}+gold+tasks+imported"
            )
        match = re.fullmatch(r"/batch/(\d+)/gold/assign", path)
        if match:
            labeler_ids = [
                typed_id(value, "labeler id")
                for value in fields.get("labeler_id") or []
            ]
            created = store.assign_gold(
                int(match.group(1)), labeler_ids, field("actor")
            )
            return (
                f"/batch/{match.group(1)}/gold?msg={created}+gold+assignments+created"
            )
        match = re.fullmatch(r"/batch/(\d+)/gold/(\d+)/(withdraw|restore)", path)
        if match:
            store.set_gold_status(
                int(match.group(1)),
                int(match.group(2)),
                "withdrawn" if match.group(3) == "withdraw" else "active",
                field("actor"),
                field("reason"),
            )
            return f"/batch/{match.group(1)}/gold?msg=Gold+task+updated"
        return None
