"""Batch overview sections: quality bar and attached instructions."""

from typing import TYPE_CHECKING

from ..store_common import DETECTION_FINAL_MATCH_NOTE
from .batches_overview_types import OverviewBatch, OverviewQuality, OverviewStore
from .common import PagesShellContract, esc


class BatchesOverviewSectionsMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> OverviewStore: ...

    def _batch_overview_bar_section(
        self, batch_id: int, batch: OverviewBatch, detection: bool
    ) -> str:
        bar = batch["quality_bar_percent"]
        if detection:
            bar_section = (
                "<h2>Quality bar for automatic send-back</h2>"
                "<p>No quality bar applies to this batch: a bar is a "
                "percent match with the final label, and "
                + esc(DETECTION_FINAL_MATCH_NOTE)
                + ". Send work back from a task page.</p>"
            )
        else:
            bar_text = (
                f"{bar:.2f}% match with the final label, set by "
                f"{esc(batch['quality_bar_set_by'])}"
                if bar is not None
                else "none set — no automatic send-back"
            )
            bar_section = (
                "<h2>Quality bar for automatic send-back</h2>"
                f"<p>Current bar: {bar_text}.</p>"
                + self.form(
                    f"/batch/{batch_id}/quality-bar",
                    "<label>Bar, percent match with final label "
                    '<input name="percent" type="number" min="0" '
                    'max="100" step="any" required></label> '
                    '<label>Set by <input name="set_by" required></label>',
                    "Set quality bar",
                )
                + self.form(
                    f"/batch/{batch_id}/clear-quality-bar",
                    '<label>Cleared by <input name="actor" required></label>',
                    "Clear quality bar",
                )
                + self.form(
                    f"/batch/{batch_id}/send-back-below-bar",
                    '<label>Rework note <input name="reason" required>'
                    "</label> <label>Sent back by "
                    '<input name="requested_by" required></label> '
                    "<label>Recorded date (YYYY-MM-DD; blank = today) "
                    '<input name="recorded_date" type="date"></label> ',
                    "Send back wrong work of labelers below the bar",
                )
            )
        return bar_section

    def _batch_overview_instructions_section(
        self, batch_id: int, batch: OverviewBatch, quality: OverviewQuality
    ) -> str:
        attached = quality.get("instructions")
        version_options = "".join(
            f'<option value="{v["id"]}">{esc(s["name"])} version '
            f"{v['version_no']} ({esc(v['status'])})</option>"
            for s in self.store.list_instruction_sets()
            if sorted(s["label_set"]) == sorted(batch["label_set"])
            for v in s["versions"]
            if v["status"] != "withdrawn"
        )
        instructions_section = (
            (
                f"<p>Attached: {esc(attached['set_name'])} version "
                f"{attached['version_no']} — {esc(attached['text'])} "
                "Assignments cite: "
                + esc(
                    ", ".join(
                        f"{v['set_name']} version {v['version_no']}"
                        for v in attached.get("assignment_versions", [])
                    )
                    or f"version {attached['version_no']}"
                )
                + "; newer versions are never retro-applied.</p>"
                if attached
                else "<p>No instructions recorded for this batch.</p>"
            )
            + (
                self.form(
                    f"/batch/{batch_id}/instructions",
                    f'<label>Version <select name="version_id">'
                    f"{version_options}</select></label> "
                    '<label>Attached by <input name="actor" required></label> '
                    "<label>Why (required when correcting a citation) "
                    '<input name="reason"></label>',
                    "Attach instruction version",
                )
                if version_options
                else "<p>No instruction set matches this label set yet — "
                '<a href="/instructions">write one</a>.</p>'
            )
            + (
                self.form(
                    f"/batch/{batch_id}/instructions/detach",
                    '<label>Detached by <input name="actor" required></label> '
                    '<label>Why <input name="reason" required></label>',
                    "Detach (only before assignment)",
                )
                if attached
                else ""
            )
        )
        return instructions_section
