"""Item/adjudication screen methods split from pages/batches.py; behavior unchanged."""

from collections.abc import Sequence

from ..store_common import Annotation
from .batches_item_print import (
    BatchesItemPrintPagesMixin,
    median_annotations_text,
)
from .common import PagesShellContract, esc
from .register_common import submission_answer_html


class BatchesItemPagesMixin(BatchesItemPrintPagesMixin, PagesShellContract):
    def item_page(
        self,
        item_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        found = self._item_state_and_batch(item_id)
        if found is None:
            return None
        state, item, batch = found
        metadata_rows = "".join(
            f'<tr><th>{esc(k)}</th><td dir="auto">{esc(v)}</td></tr>'
            for k, v in item["metadata"].items()
        )
        answers = ""
        for assignment in state["assignments"]:
            answer_text = submission_answer_html(
                self._boxes_text, assignment["submission"]
            )
            actions = ""
            if assignment["status"] == "submitted":
                actions += self.form(
                    f"/assignment/{assignment['id']}/rework",
                    '<label>What to fix <input name="reason" required></label> '
                    '<label>Sent back by <input name="requested_by" required></label> '
                    "<label>Recorded date (YYYY-MM-DD; blank = today) "
                    '<input name="recorded_date" type="date"></label> ',
                    "Send back for rework",
                )
            if assignment["status"] == "rework":
                actions += self.form(
                    f"/assignment/{assignment['id']}/recall-rework",
                    '<label>Recalled by <input name="actor" required></label> '
                    "<label>Recorded date (YYYY-MM-DD; blank = today) "
                    '<input name="recorded_date" type="date"></label> ',
                    "Recall send-back",
                )
            if assignment["status"] == "pending":
                actions += self.form(
                    f"/assignment/{assignment['id']}/remove",
                    "",
                    "Remove pending assignment",
                )
                options = "".join(
                    f'<option value="{entry["id"]}">{esc(entry["name"])}</option>'
                    for entry in self.store.list_labelers()
                )
                actions += self.form(
                    f"/assignment/{assignment['id']}/reassign",
                    f'<label>Reassign to <select name="labeler_id">'
                    f"{options}</select></label>",
                    "Reassign (starts blind)",
                )
            if assignment["status"] == "rework":
                open_rework = assignment["open_rework"]
                note = open_rework["reason"] if open_rework else ""
                actions += self.form(
                    f"/assignment/{assignment['id']}/edit-rework-note",
                    '<label>New rework note <input name="note" '
                    f'value="{esc(note)}" required></label> '
                    '<label>Edited by <input name="actor"></label>',
                    "Edit rework note",
                )
            answers += (
                f"<tr><td>{esc(assignment['labeler_name'])}</td>"
                f"<td>{esc(assignment['kind'])}</td>"
                f"<td>{esc(assignment['status'])}</td>"
                f"<td>{answer_text}</td><td>{actions}</td></tr>"
            )
        cancelled = ", ".join(c["labeler_name"] for c in state["cancelled"]) or "none"
        final = state["final"]
        detection = batch["task_type"] == "detection"
        final_noun = "Final box set" if detection else "Final label"
        final_text = (
            f"{esc(final['label'] or self._boxes_text(final['annotations']))} "
            f"({esc(final['provenance'])}, "
            f"by {esc(final['by'])}"
            + (f" — {esc(final['reason'])}" if final["reason"] else "")
            + ")"
            if final
            else f"none yet ({esc(state['no_final_reason'])})"
        )
        if batch["task_type"] == "classification":
            label_inputs = "".join(
                f'<label><input type="radio" name="final_label" '
                f'value="{esc(label)}"> {esc(label)}</label> '
                for label in batch["label_set"]
            )
        else:
            label_inputs = (
                "<p>Final boxes, one per line as "
                "<code>label,x,y,width,height</code> "
                f"({esc(batch['box_coord'] or 'pixels')}):</p>"
                '<textarea name="final_boxes" rows="4"></textarea>'
            )
        why_final = (
            "Why is this the final box set? (required) "
            if detection
            else "Why is this the final label? (required) "
        )
        adjudication_form = self.form(
            f"/item/{item_id}/adjudicate",
            '<input type="hidden" name="expected" '
            f'value="{esc(self.store.adjudication_token(item_id))}">'
            f"<p>{label_inputs}</p>"
            f"<p><label>{why_final}"
            '<input name="reason" required></label></p>'
            '<p><label>Adjudicated by <input name="adjudicator" required>'
            "</label></p>",
            "Save adjudication",
        )
        undo_adjudication = ""
        if state["adjudication"]:
            undo_adjudication = self.form(
                f"/item/{item_id}/undo-adjudication",
                '<label>Undone by <input name="actor" required></label>',
                "Undo adjudication",
            )
        accept_form = self.form(
            f"/item/{item_id}/accept-single",
            '<label>Accepted by <input name="accepted_by" required></label> '
            '<label>Why <input name="reason" required></label>',
            "Accept single box set as final"
            if detection
            else "Accept single label as final",
        )
        undo_accept = ""
        if state["accepted_single"]:
            undo_accept = self.form(
                f"/item/{item_id}/undo-accept-single",
                '<label>Undone by <input name="actor" required></label>',
                "Undo single-label acceptance",
            )
        corrections = [
            c
            for c in self.store.list_final_corrections(batch["id"])
            if c["item_id"] == item_id
        ]
        correction_history = "".join(
            f"<li>Version {c['previous_version_no']} -&gt; "
            f"{c['version_no']}: "
            f"{esc(c['previous_label'] or self._boxes_text(c['previous_annotations']))}"
            f" ({esc(c['previous_provenance'])}, by "
            f"{esc(c['previous_by'])} — {esc(c['previous_reason'])}) "
            f"-&gt; {esc(c['new_label'] or self._boxes_text(c['new_annotations']))} "
            f"(adjudicated), {esc(c['status'])}, by "
            f"{esc(c['corrected_by'])}; new fact: "
            f"{esc(c['new_fact'])} — {esc(c['reason'])}"
            + (
                self.form(
                    f"/final-correction/{c['id']}/withdraw",
                    '<label>Why withdraw <input name="reason" required></label> '
                    '<label>Withdrawn by <input name="actor" required></label>',
                    "Withdraw correction (restore prior version)",
                )
                if c["status"] == "current"
                else f"; withdrawn by {esc(c['withdrawn_by'])}: "
                f"{esc(c['withdraw_reason'])}"
            )
            + "</li>"
            for c in corrections
        )
        if self.store.list_deliveries(batch["id"]) and final:
            correction_section = (
                "<p>This batch has been delivered. The delivered "
                "files and quality report are frozen snapshots; "
                "correcting this final needs a new fact and a "
                "written reason, previews the diff and what it "
                "affects, and creates a new delivery version beside "
                "the old one. The old files never change.</p>"
                + self.form(
                    f"/item/{item_id}/correct-final/preview",
                    f"<p>{label_inputs}</p>"
                    "<p><label>New fact (required) "
                    '<input name="new_fact" required></label></p>'
                    "<p><label>Why correct the old final? (required) "
                    '<input name="reason" required></label></p>'
                    "<p><label>Corrected by "
                    '<input name="corrected_by" required></label></p>'
                    "<p><label>Correction recorded date (YYYY-MM-DD; "
                    'blank = today) <input name="recorded_date" '
                    'type="date"></label></p>',
                    "Preview correction",
                )
            )
        else:
            correction_section = (
                "<p>Available after this batch is delivered: a "
                "correction then creates a new delivery version "
                "beside the frozen old one.</p>"
            )
        if correction_history:
            correction_section += (
                f"<h3>Correction history</h3><ul>{correction_history}</ul>"
            )
        image_html = ""
        if item["image"]:
            image_html = (
                f"<p>Image: <code>{esc(item['image'])}</code>"
                + (f" ({item['width']}x{item['height']})" if item["width"] else "")
                + "</p>"
            )
            if item["image"].startswith(("http://", "https://")):
                image_html += (
                    f'<p><img src="{esc(item["image"])}" alt="" '
                    'style="max-width:100%"></p>'
                )
        exclusion = state["exclusion"]
        body = f"""
        <p><a href="/batch/{batch["id"]}/items">Back to tasks</a> ·
        <a href="/batch/{batch["id"]}/disagreements">Disagreements</a> ·
        <a href="/item/{item_id}/print">Printable task page</a> ·
        <a href="/item/{item_id}.csv">Download task as CSV</a> ·
        <a href="/item/{item_id}/history/print">Printable task
        history</a> ·
        <a href="/item/{item_id}/history.csv">Task history (CSV)</a></p>
        <div class="task-text" dir="auto">{esc(item["text"] or "")}</div>
        {image_html}
        <table>{metadata_rows}</table>
        <p>{final_noun}: <strong>{final_text}</strong></p>
        <p>Cancelled annotations (never counted as labels): {esc(cancelled)}</p>
        <h2>Answers (QA lead view)</h2>
        <p>Median annotations per submitted assignment: {
            median_annotations_text(state["assignments"])
        } (the middle current annotation count among submitted
        assignments, each weighted equally; pending or withdrawn
        assignments stay outside, and with none submitted it is
        undefined, never zero).</p>
        <table><tr><th>Labeler</th><th>Kind</th><th>Status</th>
        <th>Answer</th><th>Actions</th></tr>{answers}</table>
        <h2>Adjudicate</h2>
        <p>{"Pick the final box set" if detection else "Pick the final label"}
        and write why. Changing an adjudication
        needs a new written reason; the previous decision stays in the
        batch events.</p>
        {adjudication_form}{undo_adjudication}
        <h2>Single-labeled acceptance</h2>
        {accept_form}{undo_accept}
        <h2>Correct delivered final</h2>
        {correction_section}
        <h2>Exclude from delivery</h2>
        <p>{
            esc(
                "Excluded: "
                + exclusion["reason"]
                + " (by "
                + exclusion["excluded_by"]
                + ")"
                if exclusion
                else "Not excluded."
            )
        }</p>
        {
            self.form(
                f"/item/{item_id}/exclude",
                '<label>Why <input name="reason" required></label> '
                '<label>Excluded by <input name="excluded_by" required></label>',
                "Exclude this task from delivery",
            )
        }
        {
            self.form(
                f"/item/{item_id}/unexclude",
                '<label>Undone by <input name="actor"></label>',
                "Undo exclusion",
            )
        }
        <h2>Task history</h2>
        <ul>{
            "".join(
                f"<li>{esc(e['created_at'])} {esc(e['kind'])} "
                f"{esc(e['actor'] or '')} {esc(e['detail'] or '')}</li>"
                for e in self.store.list_events(
                    batch["id"], self.store.count_events(batch["id"])
                )
                if e["item_id"] == item_id
            )
            or "<li>No events yet.</li>"
        }</ul>
        """
        return self.page(
            f"Task {item['external_id']} — {batch['name']}", body, message, error
        )

    @staticmethod
    def _boxes_text(annotations: Sequence[Annotation]) -> str:
        return "; ".join(
            f"{a['label']} {a['bbox']} {a.get('coord') or ''}" for a in annotations
        )
