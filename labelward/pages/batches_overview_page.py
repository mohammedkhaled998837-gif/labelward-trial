"""The batch overview screen."""

from typing import TYPE_CHECKING

from ..batch_summary_print import (
    final_counts_total,
    label_final_rows,
    median_finals_per_label_text,
)
from .all_acceptance_decisions_print import (
    median_acceptance_decisions_per_batch_text,
)
from .all_adjudication_decisions_print import (
    median_adjudication_decisions_per_batch_text,
)
from .batches_overview_sections import BatchesOverviewSectionsMixin
from .batches_overview_types import OverviewStore as OverviewStore
from .batches_quality import BatchesQualityPagesMixin
from .common import PagesShellContract, esc
from .events_print import median_events_per_kind_text
from .removed_assignments_print import (
    median_removed_assignments_per_task_text,
)


class BatchesOverviewPageMixin(
    BatchesOverviewSectionsMixin, BatchesQualityPagesMixin, PagesShellContract
):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed. OverviewStore narrows
    # the quality mixin's store surface to what these screens read.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> OverviewStore: ...

    def batch_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality = self.store.quality(batch_id)
        labelers = self.store.list_labelers()
        checkboxes = (
            "".join(
                f'<label><input type="checkbox" name="labeler_id" '
                f'value="{entry["id"]}"> {esc(entry["name"])}</label> '
                for entry in labelers
            )
            or "No labelers yet — add them on the Labelers page."
        )
        assignment_rows = ""
        for p in quality["per_labeler"]:
            assignment_rows += (
                f"<tr><td>{esc(p['name'])}</td><td>{p['assigned']}</td>"
                f"<td>{p['submitted']}</td><td>{p['pending']}</td>"
                f"<td>{p['rework']}</td><td>{p['cancelled']}</td></tr>"
            )
        detection, final_noun, final_counts, final_total = final_counts_total(
            batch, quality
        )
        bar_section = self._batch_overview_bar_section(batch_id, batch, detection)
        instructions_section = self._batch_overview_instructions_section(
            batch_id, batch, quality
        )
        boxes_text = self._boxes_text
        recent_events = self.store.list_events(batch_id, 30)
        events_total = self.store.count_events(batch_id)
        events_heading = (
            f"Recent events (latest {len(recent_events)} of {events_total})"
            if events_total > len(recent_events)
            else "Recent events"
        )
        events = "".join(
            f"<li>{esc(e['created_at'])} {esc(e['kind'])} "
            f"{esc(e['actor'] or '')} {esc(e['detail'] or '')}</li>"
            for e in recent_events
        )
        all_events = (
            self.store.list_events(batch_id, events_total) if events_total else []
        )
        median_events_text = median_events_per_kind_text(all_events)
        median_acceptance_text = median_acceptance_decisions_per_batch_text(
            self.store.list_acceptance_decision_events()
        )
        median_adjudication_text = median_adjudication_decisions_per_batch_text(
            self.store.list_adjudication_decision_events()
        )
        body = f"""
        <p>{esc(batch["task_type"])} batch, {batch["item_count"]} tasks,
        labels: {esc(", ".join(batch["label_set"]))}. Created
        {esc(batch["created_at"])} from {esc(batch["source_format"])}.
        Overlap chosen: {
            esc(
                batch["overlap_count"]
                if batch["overlap_count"] is not None
                else "not chosen yet"
            )
        }.</p>
        <p>{final_noun}: {final_total} of {quality["items_total"]}
        (agreed {final_counts.get("agreed", 0)},
        adjudicated {final_counts.get("adjudicated", 0)},
        single-labeled {final_counts.get("single-labeled", 0)});
        open rework: {len(quality["open_rework"])}.</p>
        <p>Median finals per label: {
            median_finals_per_label_text(label_final_rows(batch, quality, detection))
        } (the middle per-label final count over every label in
        the label set, or the mean of the two middle counts; a
        label with no finals counts a real 0, and with no labels
        it is undefined, never 0; median definition:
        NIST/SEMATECH e-Handbook 1.3.5.1). No typical
        finals-per-label count is set.</p>
        <nav>
          <a href="/batch/{batch_id}/items">Tasks</a>
          <a href="/batch/{batch_id}/disagreements">Agreement &amp; disagreements</a>
          <a href="/batch/{batch_id}/boxes">Box agreement (IoU)</a>
          <a href="/batch/{
            batch_id
        }/disagreements#span-agreement">Text span agreement</a>
          <a href="/batch/{batch_id}/triage">Adjudication triage</a>
          <a href="/batch/{batch_id}/duplicates">Duplicate tasks</a>
          <a href="/batch/{batch_id}/confusion">Confusion matrices</a>
          <a href="/batch/{batch_id}/throughput">Labeler throughput</a>
          <a href="/batch/{batch_id}/time-outliers">Lead-time outliers</a>
          <a href="/batch/{batch_id}/revisions">Answer revisions</a>
          <a href="/batch/{batch_id}/error-trend">Error-cause trend</a>
          <a href="/batch/{batch_id}/quality">Per-labeler quality</a>
          <a href="/batch/{batch_id}/gold">Gold tasks</a>
          <a href="/batch/{batch_id}/gold-coverage">Gold coverage per label</a>
          <a href="/batch/{batch_id}/review-sample">Review sample</a>
          <a href="/batch/{batch_id}/capacity">Completion forecast</a>
          <a href="/batch/{batch_id}/split">Dataset split</a>
          <a href="/batch/{batch_id}/deliver">Deliver</a>
          <a href="/batch/{batch_id}/delivery-checklist">Delivery checklist</a>
          <a href="/batch/{batch_id}/delivery-print">Delivery note (print)</a>
          <a href="/batch/{batch_id}/client-feedback">Client feedback</a>
          <a href="/batch/{batch_id}/guideline-version">Guideline version</a>
          <a href="/batch/{batch_id}/review-sla">Review turnaround</a>
          <a href="/batch/{batch_id}/archive">Archive finished batch</a>
          <a href="/batch/{batch_id}/rework-queue">Rework queue</a>
          <a href="/batch/{batch_id}/calibration">Calibration</a>
          <a href="/batch/{batch_id}/quality-gate">Quality gate</a>
          <a href="/batch-compare">Batch compare</a>
          <a href="/batch/{batch_id}/span-review">Span review queue</a>
          <a href="/batch/{batch_id}/summary-print">Printable batch summary</a>
        </nav>
        <h2>Project</h2>
        <p>Project: {esc(batch.get("project_name") or "Unassigned (No project)")}.
        Changing it after the month is issued keeps the issued
        report frozen and shows a then / now / delta project line
        on the Periods page.</p>
        <p><a href="/batch/{batch_id}/project/print">Printable
        batch project</a> ·
        <a href="/batch/{batch_id}/project.csv">Batch
        project (CSV)</a></p>
        {
            self.form(
                f"/batch/{batch_id}/project",
                self._project_choices_html()
                + ' <label>Reason <input name="reason" required>'
                "</label>",
                "Change batch project",
            )
        }
        <h2>Labeling instructions</h2>
        {instructions_section}
        <p><a href="/batch/{batch_id}/instructions/print">Printable
        batch instructions</a> ·
        <a href="/batch/{batch_id}/instructions.csv">Batch
        instructions (CSV)</a> ·
        <a href="/batch/{batch_id}/instructions-history/print">Printable
        instructions history</a> ·
        <a href="/batch/{batch_id}/instructions-history.csv">Instructions
        history (CSV)</a> ·
        <a href="/instruction-attachment-decisions/print">Printable
        instruction-attachment decisions across batches</a> ·
        <a href="/instruction-attachment-decisions.csv">Instruction-attachment
        decisions (CSV)</a></p>
        <h2>Assignment</h2>
        <table><tr><th>Labeler</th><th>Assigned</th><th>Submitted</th>
        <th>Pending</th><th>Rework</th><th>Cancelled</th></tr>
        {assignment_rows or '<tr><td colspan="6">No assignments yet.</td></tr>'}</table>
        <p>Assignment fills the gaps: work that arrived with the import is
        never duplicated or reassigned. The overlap subset is spread evenly
        through the batch in import order.</p>
        <p>Removed assignments {
            sum(1 for e in all_events if e["kind"] == "assignment_removed")
        }. Median removed assignments per task: {
            median_removed_assignments_per_task_text(
                [e for e in all_events if e["kind"] == "assignment_removed"]
            )
        } (the middle per-task removal count over the tasks with a
        recorded removal, or the mean of the two middle counts;
        tasks with no removal stay outside, and with no removals
        it is undefined, never 0; median definition:
        NIST/SEMATECH e-Handbook 1.3.5.1). No typical removal
        count is set.</p>
        <p><a href="/batch/{batch_id}/assignments/print">Printable
        batch assignments</a> ·
        <a href="/batch/{batch_id}/assignments.csv">Batch
        assignments (CSV)</a> ·
        <a href="/all-assignments/print">Printable assignments
        across batches</a> ·
        <a href="/all-assignments.csv">Assignments across batches
        (CSV)</a> ·
        <a href="/batch/{batch_id}/removed-assignments/print">Printable
        removed assignments</a> ·
        <a href="/batch/{batch_id}/removed-assignments.csv">Removed
        assignments (CSV)</a> ·
        <a href="/batch/{batch_id}/previous-answers/print">Printable
        previous answers</a> ·
        <a href="/batch/{batch_id}/previous-answers.csv">Previous
        answers (CSV)</a> ·
        <a href="/batch/{batch_id}/withdrawn-labels/print">Printable
        withdrawn labels</a> ·
        <a href="/batch/{batch_id}/withdrawn-labels.csv">Withdrawn
        labels (CSV)</a> ·
        <a href="/withdrawn-label-decisions/print">Printable
        withdrawn-label decisions</a> ·
        <a href="/withdrawn-label-decisions.csv">Withdrawn-label
        decisions (CSV)</a> ·
        <a href="/gold-decisions/print">Printable gold
        decisions across batches</a> ·
        <a href="/gold-decisions.csv">Gold decisions (CSV)</a> ·
        <a href="/batch/{batch_id}/reassigned-assignments/print">Printable
        reassigned assignments</a> ·
        <a href="/batch/{batch_id}/reassigned-assignments.csv">Reassigned
        assignments (CSV)</a> ·
        <a href="/reassignment-decisions/print">Printable reassignment
        decisions across batches</a> ·
        <a href="/reassignment-decisions.csv">Reassignment decisions
        across batches (CSV)</a> ·
        <a href="/batch/{batch_id}/exclusions/print">Printable
        task exclusions</a> ·
        <a href="/batch/{batch_id}/exclusions.csv">Task
        exclusions (CSV)</a> ·
        <a href="/exclusion-decisions/print">Printable exclusion
        decisions across batches</a> ·
        <a href="/exclusion-decisions.csv">Exclusion decisions
        across batches (CSV)</a> ·
        <a href="/batch/{batch_id}/rework-note-edits/print">Printable
        rework note edits</a> ·
        <a href="/batch/{batch_id}/rework-note-edits.csv">Rework
        note edits (CSV)</a> ·
        <a href="/rework-note-decisions/print">Printable rework-note
        decisions across batches</a> ·
        <a href="/rework-note-decisions.csv">Rework-note decisions
        across batches (CSV)</a></p>
        {
            self.form(
                f"/batch/{batch_id}/assign",
                f"<p>{checkboxes}</p>"
                "<p><label>How many tasks are double-labeled (overlap)? "
                "Choose a number, 0 included — the program does not choose "
                'for you. <input name="overlap_count" type="number" min="0" '
                "required></label></p>",
                "Assign / fill gaps",
            )
        }
        {bar_section}
        <p><a href="/batch/{batch_id}/quality-bar/print">Printable
        quality bar</a> ·
        <a href="/batch/{batch_id}/quality-bar.csv">Quality bar
        (CSV)</a> ·
        <a href="/quality-bar-decisions/print">Printable quality-bar
        decisions across batches</a> ·
        <a href="/quality-bar-decisions.csv">Quality-bar decisions
        (CSV)</a></p>
        <h2>Single-labeled tasks</h2>
        <p><a href="/batch/{batch_id}/accepted-singles/print">Printable
        accepted singles</a> ·
        <a href="/batch/{batch_id}/accepted-singles.csv">Accepted
        singles (CSV)</a> ·
        <a href="/all-accepted-singles/print">Printable accepted
        singles across batches</a> ·
        <a href="/all-accepted-singles.csv">Accepted singles across
        batches (CSV)</a> ·
        <a href="/batch/{batch_id}/undone-acceptances/print">Printable
        undone acceptances</a> ·
        <a href="/batch/{batch_id}/undone-acceptances.csv">Undone
        acceptances (CSV)</a> ·
        <a href="/batch/{batch_id}/acceptance-decisions/print">Printable
        acceptance decisions</a> ·
        <a href="/batch/{batch_id}/acceptance-decisions.csv">Acceptance
        decisions (CSV)</a> ·
        <a href="/acceptance-decisions/print">Printable acceptance
        decisions across batches</a> ·
        <a href="/acceptance-decisions.csv">Acceptance decisions
        across batches (CSV)</a></p>
        <p>Median acceptance decisions per batch: {median_acceptance_text}
        (the middle recorded acceptance decision count per batch
        named in the across-batches register, each such batch
        weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
        typical decision count imposed).</p>
        {
            self.form(
                f"/batch/{batch_id}/accept-singles",
                '<label>Accepted by <input name="accepted_by" required></label> '
                '<label>Why <input name="reason" required></label>',
                "Accept all finished single-labeled tasks as final",
            )
        }
        <h2>Label set</h2>
        <p>Current: {esc(", ".join(batch["label_set"]))}. Adding a label does
        not retroactively import records rejected for it. Removing a label
        in use is refused, naming how many tasks use it.</p>
        <p><a href="/batch/{batch_id}/label-set/print">Printable
        label set</a> ·
        <a href="/batch/{batch_id}/label-set.csv">Label set (CSV)</a> ·
        <a href="/label-change-decisions/print">Printable label-change
        decisions across batches</a> ·
        <a href="/label-change-decisions.csv">Label-change decisions
        across batches (CSV)</a></p>
        {
            self.form(
                f"/batch/{batch_id}/labels/add",
                '<label>New label <input name="label" required></label> '
                '<label>Added by <input name="actor"></label>',
                "Add label",
            )
        }
        {
            self.form(
                f"/batch/{batch_id}/labels/remove",
                '<label>Label <input name="label" required></label> '
                '<label>Removed by <input name="actor"></label>',
                "Remove unused label",
            )
        }
        {
            self.form(
                f"/batch/{batch_id}/labels/rename",
                '<label>Old label <input name="old_label" required></label> '
                '<label>New label <input name="new_label" required></label> '
                '<label>Renamed by <input name="actor"></label>',
                "Rename label everywhere (history keeps the old name)",
            )
        }
        <h2>Correct this batch</h2>
        <p><a href="/batch/{batch_id}/name-history/print">Printable
        batch name history</a> ·
        <a href="/batch/{batch_id}/name-history.csv">Batch name
        history (CSV)</a> ·
        <a href="/batch-identity-decisions/print">Printable
        batch-identity decisions</a> ·
        <a href="/batch-identity-decisions.csv">Batch-identity
        decisions (CSV)</a></p>
        {
            self.form(
                f"/batch/{batch_id}/rename",
                f'<label>New name <input name="name" '
                f'value="{esc(batch["name"])}" required></label>',
                "Rename batch",
            )
        }
        {
            self.form(
                f"/batch/{batch_id}/delete",
                "<label>Type the batch name exactly to reverse this import "
                'and delete the batch <input name="confirm_name" required></label>',
                "Reverse import / delete batch",
            )
        }
        <h2>Final corrections</h2>
        <ul>{
            "".join(
                f'<li>Task <a href="/item/{c["item_id"]}">'
                f"{esc(c['external_id'])}</a>: "
                f"{esc(c['previous_label'] or boxes_text(c['previous_annotations']))} "
                f"({esc(c['previous_provenance'])}) -&gt; "
                f"{esc(c['new_label'] or self._boxes_text(c['new_annotations']))} "
                f"(adjudicated), delivery version "
                f"{c['previous_version_no']} -&gt; {c['version_no']}, "
                f"{esc(c['status'])}, by {esc(c['corrected_by'])}; new "
                f"fact: {esc(c['new_fact'])} — {esc(c['reason'])}"
                + (
                    f"; withdrawn by {esc(c['withdrawn_by'])}: "
                    f"{esc(c['withdraw_reason'])}"
                    if c["status"] == "withdrawn"
                    else ""
                )
                + "</li>"
                for c in quality.get("corrections", [])
            )
            or "<li>No delivered final has been corrected.</li>"
        }</ul>
        <p><a href="/batch/{batch_id}/final-corrections/print">Printable
        final corrections</a> ·
        <a href="/batch/{batch_id}/final-corrections.csv">Final
        corrections (CSV)</a> ·
        <a href="/final-corrections/print">Printable final
        corrections across batches</a> ·
        <a href="/final-corrections.csv">Final corrections across
        batches (CSV)</a> ·
        <a href="/batch/{batch_id}/adjudications/print">Printable
        adjudications</a> ·
        <a href="/batch/{batch_id}/adjudications.csv">Adjudications
        (CSV)</a> ·
        <a href="/batch/{batch_id}/undone-adjudications/print">Printable
        undone adjudications</a> ·
        <a href="/batch/{batch_id}/undone-adjudications.csv">Undone
        adjudications (CSV)</a> ·
        <a href="/adjudication-decisions/print">Printable adjudication
        decisions across batches</a> ·
        <a href="/adjudication-decisions.csv">Adjudication decisions
        across batches (CSV)</a> ·
        <a href="/batch/{batch_id}/recalled-send-backs/print">Printable
        recalled send-backs</a> ·
        <a href="/batch/{batch_id}/recalled-send-backs.csv">Recalled
        send-backs (CSV)</a> ·
        <a href="/batch/{batch_id}/send-backs/print">Printable
        send-backs</a> ·
        <a href="/batch/{batch_id}/send-backs.csv">Send-backs
        (CSV)</a> ·
        <a href="/send-back-decisions/print">Printable send-back
        decisions</a> ·
        <a href="/send-back-decisions.csv">Send-back decisions
        (CSV)</a> ·
        <a href="/review-verdict-decisions/print">Printable review
        verdict decisions</a> ·
        <a href="/review-verdict-decisions.csv">Review verdict
        decisions (CSV)</a></p>
        <p>Median adjudication decisions per batch: {median_adjudication_text}
        (the middle recorded adjudication decision count per batch
        named in the across-batches register, each such batch
        weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
        typical decision count imposed).</p>
        <h2>{esc(events_heading)}</h2>
        <p>Median events per kind: {median_events_text} (the middle
        kind count over the kinds recorded in the whole log, or the
        mean of the two middle counts; kinds with no event are not
        invented rows, and with no events it is undefined, never 0;
        median definition: NIST/SEMATECH e-Handbook 1.3.5.1). No
        typical events-per-kind count is set.</p>
        <ul>{events or "<li>None yet.</li>"}</ul>
        <p><a href="/batch/{batch_id}/events/print">Printable event
        log</a> · <a href="/batch/{batch_id}/events.csv">Event log
        (CSV)</a> ·
        <a href="/all-events/print">Printable event log across
        batches</a> · <a href="/all-events.csv">Event log across
        batches (CSV)</a></p>
        """
        return self.page(batch["name"], body, message, error)
