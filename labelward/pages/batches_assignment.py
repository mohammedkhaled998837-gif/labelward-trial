"""Assignment/delivery screen methods; behavior unchanged."""

import io
from typing import TYPE_CHECKING

from .. import exporters
from ..csv_writer import csv_writer
from ..store_common import _csv_cell
from .batches_assignment_types import AssignmentStore, Delivery, DeliveryVersion
from .common import PagesShellContract, esc
from .delivery_history_print import median_files_per_version_text
from .delivery_plan_print import (
    blocked_share_text,
    deliverable_share_text,
    median_blocked_per_reason_text,
)
from .print_style import PRINT_SIGN_FOOTER, TASK_TEXT_RULE, print_head
from .register_common import submission_answer_html, submission_answer_texts


class BatchesAssignmentPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> AssignmentStore: ...

    def assignment_page(
        self,
        assignment_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        assignment = self.store.get_assignment(assignment_id)
        if not assignment:
            return None
        metadata_rows = "".join(
            f'<tr><th>{esc(k)}</th><td dir="auto">{esc(v)}</td></tr>'
            for k, v in assignment["metadata"].items()
            if not k.endswith("_read_as")
        )
        rework_note = ""
        if assignment["open_rework"]:
            rework_note = (
                f'<p class="warn">Sent back by '
                f"{esc(assignment['open_rework']['requested_by'])}: "
                f"{esc(assignment['open_rework']['reason'])}</p>"
            )
        own = ""
        if assignment["submission"]:
            own = (
                "<p>Your current answer: <strong>"
                + esc(
                    assignment["submission"]["label"]
                    or self._boxes_text(assignment["submission"]["annotations"])
                )
                + "</strong>. Submitting again corrects it; the previous "
                "answer stays in the history.</p>"
            )
        if assignment["task_type"] == "classification":
            inputs = "".join(
                f'<label><input type="radio" name="label" '
                f'value="{esc(label)}"> {esc(label)}</label> '
                for label in assignment["label_set"]
            )
        else:
            inputs = (
                "<p>Boxes, one per line as "
                "<code>label,x,y,width,height</code> "
                f"({esc(assignment['box_coord'] or 'pixels')}; labels: "
                f"{esc(', '.join(assignment['label_set']))}):</p>"
                '<textarea name="boxes" rows="5"></textarea>'
            )
        image_html = ""
        if assignment["image"]:
            image_html = f"<p>Image: <code>{esc(assignment['image'])}</code></p>"
            if assignment["image"].startswith(("http://", "https://")):
                image_html += (
                    f'<p><img src="{esc(assignment["image"])}" alt="" '
                    'style="max-width:100%"></p>'
                )
        body = f"""
        <p><a href="/labeler/{assignment["labeler_id"]}">Back to your queue</a> ·
        <a href="/assignment/{assignment_id}/print">Printable assignment sheet</a> ·
        <a href="/assignment/{assignment_id}.csv">Download assignment as CSV</a></p>
        <p>Batch {esc(assignment["batch_name"])}, task
        {esc(assignment["external_id"])}, status {esc(assignment["status"])}.
        You do not see any other labeler's answer here.</p>
        {rework_note}
        <div class="task-text" dir="auto">{esc(assignment["text"] or "")}</div>
        {image_html}
        <table>{metadata_rows}</table>
        {own}
        {
            self.form(
                f"/assignment/{assignment_id}/submit",
                f"<p>{inputs}</p><p><label>Recorded date "
                "(YYYY-MM-DD; blank = today) "
                '<input name="recorded_date" type="date"></label></p>',
                "Submit boxes"
                if assignment["task_type"] == "detection"
                else "Submit label",
            )
        }
        {
            self.form(
                f"/assignment/{assignment_id}/withdraw",
                '<label>Withdrawn by <input name="actor"></label>',
                "Withdraw my boxes (kept in history, task returns to queue)"
                if assignment["task_type"] == "detection"
                else "Withdraw my label (kept in history, task returns to queue)",
            )
        }
        """
        return self.page(
            f"Label task {assignment['external_id']}", body, message, error
        )

    def assignment_print_page(self, assignment_id: int) -> bytes | None:
        """One assignment as a clean printed sheet: the same
        get_assignment as the assignment screen, so it stays blind
        — only this labeler's own answer and any open send-back,
        never another labeler's answer or a final."""
        assignment = self.store.get_assignment(assignment_id)
        if not assignment:
            return None
        metadata_rows = "".join(
            f'<tr><th>{esc(k)}</th><td dir="auto">{esc(v)}</td></tr>'
            for k, v in assignment["metadata"].items()
            if not k.endswith("_read_as")
        )
        rework_note = ""
        if assignment["open_rework"]:
            rework_note = (
                f'<p class="warn">Sent back by '
                f"{esc(assignment['open_rework']['requested_by'])}: "
                f"{esc(assignment['open_rework']['reason'])}</p>"
            )
        answer = submission_answer_html(self._boxes_text, assignment["submission"])
        image_html = ""
        if assignment["image"]:
            image_html = f"<p>Image: <code>{esc(assignment['image'])}</code></p>"
        body = (
            print_head(
                f"""Printable assignment {esc(assignment["external_id"])} —
{esc(assignment["batch_name"])}""",
                "56rem",
                TASK_TEXT_RULE,
            )
            + f"""\
<p class="no-print"><a href="/assignment/{assignment_id}">Back to assignment</a>
<a href="/assignment/{assignment_id}.csv">Download assignment as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable assignment {esc(assignment["external_id"])} —
{esc(assignment["batch_name"])}</h1>
<p>Labeler {esc(assignment["labeler_name"])} · Kind {esc(assignment["kind"])} ·
Status: {esc(assignment["status"])} · Task type {esc(assignment["task_type"])}.
Labels: {esc(", ".join(assignment["label_set"]))}.
Only this labeler's own answer is shown; no other labeler's answer
and no final appear on this sheet.</p>
{rework_note}
<div class="task-text" dir="auto">{esc(assignment["text"] or "")}</div>
{image_html}
<table>{metadata_rows}</table>
<p>Your answer: {answer}</p>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def assignment_csv(self, assignment_id: int) -> str | None:
        """One row for the assignment, same get_assignment as the
        screen; blind like the sheet."""
        assignment = self.store.get_assignment(assignment_id)
        if not assignment:
            return None
        current, original, history = submission_answer_texts(
            self._boxes_text, assignment["submission"]
        )
        rework = assignment["open_rework"]
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "batch",
                "task",
                "labeler",
                "kind",
                "status",
                "task_type",
                "label_set",
                "current",
                "original",
                "history",
                "rework_requested_by",
                "rework_reason",
            ]
        )
        writer.writerow(
            [
                _csv_cell(assignment["batch_name"]),
                _csv_cell(assignment["external_id"]),
                _csv_cell(assignment["labeler_name"]),
                assignment["kind"],
                assignment["status"],
                assignment["task_type"],
                _csv_cell(", ".join(assignment["label_set"])),
                _csv_cell(current),
                _csv_cell(original),
                _csv_cell(history),
                _csv_cell(rework["requested_by"] if rework else ""),
                _csv_cell(rework["reason"] if rework else ""),
            ]
        )
        return out.getvalue()

    def deliver_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality, deliverable, blocked = exporters.delivery_plan(self.store, batch_id)
        detection = batch["task_type"] == "detection"
        # Detection finals live in final_box_provenance, never in the
        # classification final_counts.
        final_counts = (
            (quality.get("final_box_provenance") or {})
            if detection
            else quality["final_counts"]
        )
        excluded_tasks = [
            (s, reason) for s, reason in blocked if reason.startswith("excluded:")
        ]
        blocked_tasks = [
            (s, reason) for s, reason in blocked if not reason.startswith("excluded:")
        ]
        blocked_rows = "".join(
            f"<li>Task {esc(s['item']['external_id'])}: {esc(reason)}</li>"
            for s, reason in blocked_tasks
        )
        excluded_rows = "".join(
            f"<li>Task {esc(s['item']['external_id'])}: {esc(reason)}</li>"
            for s, reason in excluded_tasks
        )
        forms = ""
        format_labels = {
            "label_studio": "Final batch — Label Studio JSON",
            "csv": "Final batch — CSV",
            "coco": "Final batch — COCO JSON (image work)",
            "report": "Quality report — Markdown",
            "report_json": "Quality report — JSON",
        }
        for fmt, label in format_labels.items():
            note = ""
            if fmt == "coco" and batch["task_type"] != "detection":
                note = (
                    '<p class="muted">This is a classification batch with '
                    "no image boxes, so no COCO file is produced for it.</p>"
                )
            forms += f"<h3>{esc(label)}</h3>{note}" + self.form(
                f"/batch/{batch_id}/deliver",
                f'<input type="hidden" name="format" value="{fmt}">'
                '<label><input type="checkbox" name="exclude_unfinished" '
                'value="1"> Explicitly exclude tasks that cannot be '
                "delivered yet (listed in the quality report)</label><br>"
                '<label>Delivery note <input name="note"></label> '
                '<label>Delivered by <input name="created_by"></label> '
                "<label>Delivery recorded date (YYYY-MM-DD; blank = "
                'today) <input name="recorded_date" type="date"></label>',
                f"Create {label} delivery",
            )
        deliveries: list[Delivery] = [
            {
                "id": d["id"],
                "format": d["format"],
                "filename": d["filename"],
                "sha256": d["sha256"],
                "delivered_count": d["delivered_count"],
                "excluded_count": d["excluded_count"],
                "created_at": d["created_at"],
                "supersedes_id": d["supersedes_id"],
                "version_no": d["version_no"],
            }
            for d in self.store.list_deliveries(batch_id)
        ]
        events = self.store.list_events(batch_id, self.store.count_events(batch_id))
        latest_by_format: dict[str, int] = {}
        for d in deliveries:
            latest_by_format[d["format"]] = d["id"]
        versions: list[DeliveryVersion] = [
            {
                "version_no": v["version_no"],
                "kind": v["kind"],
                "status": v["status"],
                "reason": v["reason"],
                "created_by": v["created_by"],
                "created_at": v["created_at"],
            }
            for v in self.store.list_delivery_versions(batch_id)
        ]
        version_status: dict[int, str] = {
            v["version_no"]: v["status"] for v in versions
        }

        def delivery_state(d: Delivery) -> str:
            version_no = d["version_no"]
            status = version_status.get(version_no) if version_no is not None else None
            if status in ("superseded", "withdrawn"):
                return status
            if latest_by_format.get(d["format"]) != d["id"]:
                return "superseded"
            if any(
                e["created_at"] > d["created_at"]
                and e["kind"]
                not in ("delivered", "final_corrected", "final_correction_withdrawn")
                for e in events
            ):
                return "stale: batch changed since this delivery"
            return "current"

        delivery_rows = (
            "".join(
                f"<tr><td>#{d['id']}</td><td>v{esc(d.get('version_no'))}</td>"
                f"<td>{esc(d['format'])}</td>"
                f'<td><a href="/delivery/{d["id"]}/download">'
                f"{esc(d['filename'])}</a></td>"
                f"<td>{d['delivered_count']}</td><td>{d['excluded_count']}</td>"
                f"<td>{esc(d['created_at'])}</td>"
                f"<td>{esc(delivery_state(d))}"
                + (f" (supersedes #{d['supersedes_id']})" if d["supersedes_id"] else "")
                + "</td>"
                f"<td><code>{esc(d['sha256'][:12])}…</code></td></tr>"
                for d in deliveries
            )
            or '<tr><td colspan="8">No deliveries yet.</td></tr>'
        )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a> ·
        <a href="/batch/{batch_id}/deliver/print">Printable delivery plan</a> ·
        <a href="/batch/{batch_id}/deliver.csv">Download delivery plan as CSV</a> ·
        <a href="/batch/{batch_id}/deliveries/print">Printable delivery
        history</a> ·
        <a href="/batch/{batch_id}/deliveries.csv">Delivery history
        (CSV)</a> ·
        <a href="/all-deliveries/print">Printable deliveries across
        batches</a> ·
        <a href="/all-deliveries.csv">Deliveries across batches
        (CSV)</a></p>
        <p>Imported {quality["items_total"]} = deliverable now {
            len(deliverable)
        } + blocked {len(blocked_tasks)} + excluded {len(excluded_tasks)}.
        {"Final box sets" if detection else "Final labels"}: agreed {
            final_counts.get("agreed", 0)
        },
        adjudicated {final_counts.get("adjudicated", 0)},
        single-labeled {final_counts.get("single-labeled", 0)}.
        Open rework: {len(quality["open_rework"])}.
        Deliverable share: {
            deliverable_share_text(len(deliverable), quality["items_total"])
        } (deliverable over imported, two decimals half-up; with
        nothing imported it is undefined, never 0, and no
        deliverable-share target is set).
        Blocked share: {
            blocked_share_text(len(blocked_tasks), quality["items_total"])
        } (blocked over imported, excluded tasks outside the
        numerator, two decimals half-up; with nothing imported
        it is undefined, never 0, and no blocked-share target
        is set).
        Median blocked tasks per reason: {
            median_blocked_per_reason_text(reason for _, reason in blocked_tasks)
        } (the middle blocked count per recorded reason, or the
        mean of the two middle counts; each recorded reason
        weighted equally, deliverable and excluded tasks outside,
        and with no blocked task it is undefined, never 0; median
        definition: NIST/SEMATECH e-Handbook 1.3.5.1). No typical
        blocked count is set.</p>
        <h2>Blocked tasks</h2>
        <ul>{blocked_rows or "<li>None.</li>"}</ul>
        <h2>Excluded tasks</h2>
        <ul>{excluded_rows or "<li>None.</li>"}</ul>
        <p>Delivery is blocked while tasks above are unfinished, unless you
        explicitly exclude them on the delivery form. A corrected delivery
        supersedes the previous delivery of the same format; earlier
        deliveries stay downloadable below, marked superseded or stale.
        Files already handed out cannot be recalled; a new delivery
        supersedes them.</p>
        {forms}
        <h2>Delivery versions</h2>
        <p>Median files per delivery version: {
            median_files_per_version_text(
                [v["version_no"] for v in versions],
                [d["version_no"] for d in deliveries],
            )
        }
        (the middle per-version file count, or the mean of the two
        middle counts; every recorded version counts once, files
        with no version number stay out, and with no delivery
        version it is undefined, never 0; median definition:
        NIST/SEMATECH e-Handbook 1.3.5.1). No typical files per
        version is set.</p>
        <table><tr><th>Version</th><th>Kind</th><th>Status</th>
        <th>Reason</th><th>By</th><th>When</th></tr>
        {
            "".join(
                f"<tr><td>{v['version_no']}</td><td>{esc(v['kind'])}</td>"
                f"<td>{esc(v['status'])}</td><td>{esc(v['reason'] or '')}</td>"
                f"<td>{esc(v['created_by'] or '')}</td>"
                f"<td>{esc(v['created_at'])}</td></tr>"
                for v in versions
            )
            or '<tr><td colspan="6">No delivery versions yet.</td></tr>'
        }
        </table>
        <h2>Deliveries</h2>
        <table><tr><th>#</th><th>Version</th><th>Format</th><th>File</th><th>Delivered</th>
        <th>Excluded</th><th>When</th><th>Supersedes</th><th>SHA-256</th></tr>
        {delivery_rows}</table>
        """
        return self.page(f"Deliver — {batch['name']}", body, message, error)
