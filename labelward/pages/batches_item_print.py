"""Item print view, item CSV, and correction preview.

Beside the assignment counts, the median annotations per
submitted assignment is the middle current annotation count
among the task's submitted assignments (the mean of the two
middle counts for an even submitted count), each such assignment
weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location. A pending or
withdrawn assignment is outside, not an invented zero; with no
submitted assignment it is undefined, never 0, and no typical
annotation count is set. `median_annotations_per_submitted_assignment`
rides on every task CSV row as the last column.
"""

import io
from collections.abc import Iterable
from fractions import Fraction
from typing import TYPE_CHECKING

from ..csv_writer import csv_writer
from ..median_common import median_count_text, median_of_counts
from ..store_common import _csv_cell
from ..store_quality_agreement import AssignmentRow
from .batches_item_types import Batch, CorrectionPreview, Item, ItemState, ItemStore
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, TASK_TEXT_RULE, print_head
from .register_common import submission_answer_html, submission_answer_texts


def median_annotations_per_submitted_assignment(
    counts: list[int | None],
) -> Fraction | None:
    """Middle annotation count among submitted assignments, exact.

    Each submitted assignment counts once with equal weight; a
    None count (no standing submission) is excluded rather than
    invented as a zero. The mean of the two middle counts for an
    even submitted count, after the NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location. No
    submitted assignment is undefined, never 0, and no typical
    annotation count is set.
    """
    return median_of_counts(count for count in counts if count is not None)


def annotation_counts(assignments: Iterable[AssignmentRow]) -> list[int | None]:
    """Current annotation count per assignment, None when the
    assignment has no standing submission (pending or withdrawn),
    so it stays outside the median instead of counting as zero."""
    counts: list[int | None] = []
    for assignment in assignments:
        submission = assignment["submission"]
        if submission is not None and submission["status"] == "active":
            counts.append(len(submission["annotations"]))
        else:
            counts.append(None)
    return counts


def median_annotations_text(assignments: Iterable[AssignmentRow]) -> str:
    median = median_annotations_per_submitted_assignment(annotation_counts(assignments))
    return median_count_text(median)


class BatchesItemPrintPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> ItemStore: ...

    def _item_state_and_batch(
        self, item_id: int
    ) -> tuple[ItemState, Item, Batch] | None:
        """The task's state, item, and batch, or None when the task
        or its batch does not exist; the screen, print sheet, and
        CSV all refuse a missing task the same way."""
        state = self.store.item_state(item_id)
        if not state or not state["item"]:
            return None
        item = state["item"]
        batch = self.store.get_batch(item["batch_id"])
        if not batch:
            return None
        return state, item, batch

    def item_print_page(self, item_id: int) -> bytes | None:
        """The single task as a clean printed sheet: the same
        item_state as the task screen, no form or navigation.
        Cancelled annotations stay named and never counted as
        labels; a task with no final names why, never a guess."""
        found = self._item_state_and_batch(item_id)
        if found is None:
            return None
        state, item, batch = found
        assignments = state["assignments"]
        submitted = sum(1 for a in assignments if a["submission"])
        pending = sum(1 for a in assignments if a["status"] == "pending")
        cancelled = ", ".join(c["labeler_name"] for c in state["cancelled"]) or "none"
        final = state["final"]
        detection = batch["task_type"] == "detection"
        final_noun = "Final box set" if detection else "Final label"
        if final:
            final_value = final["label"] or self._boxes_text(final["annotations"])
            final_text = (
                f"{esc(final_value)}</strong> ({esc(final['provenance'])}, "
                f"by {esc(final['by'])}"
                + (f" — {esc(final['reason'])}" if final["reason"] else "")
                + ")"
            )
        else:
            final_text = f"none yet ({esc(state['no_final_reason'])})</strong>"
        metadata_rows = "".join(
            f'<tr><th>{esc(k)}</th><td dir="auto">{esc(v)}</td></tr>'
            for k, v in item["metadata"].items()
        )
        rows = ""
        for assignment in assignments:
            answer = submission_answer_html(self._boxes_text, assignment["submission"])
            rows += (
                f"<tr><td>{esc(assignment['labeler_name'])}</td>"
                f"<td>{esc(assignment['kind'])}</td>"
                f"<td>{esc(assignment['status'])}</td>"
                f"<td>{answer}</td></tr>"
            )
        if not rows:
            rows = '<tr><td colspan="4">No assignments yet.</td></tr>'
        exclusion = state["exclusion"]
        exclusion_text = (
            "Excluded: "
            + exclusion["reason"]
            + " (by "
            + exclusion["excluded_by"]
            + ")"
            if exclusion
            else "Not excluded."
        )
        image_html = ""
        if item["image"]:
            image_html = f"<p>Image: <code>{esc(item['image'])}</code></p>"
        body = (
            print_head(
                f"Printable task {esc(item['external_id'])} — {esc(batch['name'])}",
                "56rem",
                TASK_TEXT_RULE,
            )
            + f"""<p class="no-print"><a href="/item/{item_id}">Back to task</a>
<a href="/item/{item_id}.csv">Download task as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable task {esc(item["external_id"])} — {esc(batch["name"])}</h1>
<p>Assignments {len(assignments)} · Submitted {submitted} ·
Pending {pending} · Cancelled annotations {len(state["cancelled"])} ·
Median annotations per submitted assignment {median_annotations_text(assignments)}.
The same answers and final as the task screen; cancelled
annotations are named and never counted as labels.</p>
<div class="task-text" dir="auto">{esc(item["text"] or "")}</div>
{image_html}
<table>{metadata_rows}</table>
<p>{final_noun}: <strong>{final_text}</p>
<p>Cancelled annotations (never counted as labels): {esc(cancelled)}</p>
<p>{esc(exclusion_text)}</p>
<h2>Answers (QA lead view)</h2>
<table><tr><th>Labeler</th><th>Kind</th><th>Status</th>
<th>Answer</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def item_csv(self, item_id: int) -> str | None:
        """One row per assignment on the task, same item_state as
        the screen; the final and cancelled count ride every row."""
        found = self._item_state_and_batch(item_id)
        if found is None:
            return None
        state, item, batch = found
        final = state["final"]
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "batch",
                "task",
                "labeler",
                "kind",
                "status",
                "current",
                "original",
                "history",
                "final",
                "final_provenance",
                "final_by",
                "final_reason",
                "cancelled_annotations",
                "excluded",
                "median_annotations_per_submitted_assignment",
            ]
        )
        median_text = median_annotations_text(state["assignments"])
        for assignment in state["assignments"]:
            current, original, history = submission_answer_texts(
                self._boxes_text, assignment["submission"]
            )
            writer.writerow(
                [
                    _csv_cell(batch["name"]),
                    _csv_cell(item["external_id"]),
                    _csv_cell(assignment["labeler_name"]),
                    assignment["kind"],
                    assignment["status"],
                    _csv_cell(current),
                    _csv_cell(original),
                    _csv_cell(history),
                    _csv_cell(
                        (final["label"] or self._boxes_text(final["annotations"]))
                        if final
                        else ""
                    ),
                    final["provenance"] if final else "",
                    _csv_cell(final["by"] if final else ""),
                    _csv_cell(final["reason"] if final else ""),
                    len(state["cancelled"]),
                    "yes" if state["exclusion"] else "no",
                    median_text,
                ]
            )
        return out.getvalue()

    def correction_preview_page(
        self, preview: CorrectionPreview, fields: dict[str, str]
    ) -> bytes:
        item, batch = preview["item"], preview["batch"]
        hidden = "".join(
            f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">'
            for name, value in fields.items()
        )
        body = f"""
        <p>Nothing has changed yet. Confirming creates delivery
        version {preview["version_no"]} beside frozen version
        {preview["previous_version_no"]}; the old files stay
        byte-identical. Cancelling changes nothing.</p>
        <p>Affected batch: {esc(", ".join(preview["affected_batches"]))}.
        Affected month: {esc(preview["affected_month"]["start"])} to
        {esc(preview["affected_month"]["end"])} (then -&gt; now in the
        month report, never silently restated).</p>
        <p>New fact: {esc(preview["new_fact"])}<br>
        Reason: {esc(preview["reason"])}<br>
        Corrected by: {esc(preview["corrected_by"])}</p>
        <h2>Diff caused by this correction</h2>
        <ul>{"".join(f"<li>{esc(line)}</li>" for line in preview["diff_lines"])}</ul>
        {
            self.form(
                f"/item/{item['id']}/correct-final",
                hidden,
                "Confirm correction: create new delivery version",
            )
        }
        <p><a href="/item/{item["id"]}">Cancel — change nothing</a></p>
        """
        return self.page(
            f"Preview correction — task {item['external_id']} — {batch['name']}", body
        )
