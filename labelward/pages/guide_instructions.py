"""Instruction-set screens: page, CSV, and printable sheet."""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction

from ..store_common import _csv_cell
from ..store_instructions_types import InstructionSetRow
from .common import esc
from .guide_types import GuidePageContract, PageMessage
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_versions_per_instruction_set(
    sets: Sequence[InstructionSetRow],
) -> Fraction | None:
    """Median version count per instruction set over the sets
    the screen, printable sheet and CSV read: each set weighted
    equally, every recorded version counted whatever its status
    because each is still a version in the register; the middle
    count, or the mean of the two middle counts for an even set
    count (NIST/SEMATECH e-Handbook of Statistical Methods,
    1.3.5.1 Measures of Location). With no instruction set the
    median is undefined, never 0. No typical version count is
    invented."""
    counts = sorted(len(iset["versions"]) for iset in sets)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_versions_per_instruction_set_text(
    sets: Sequence[InstructionSetRow],
) -> str:
    median = median_versions_per_instruction_set(sets)
    return "undefined" if median is None else f"{float(median):.2f}"


class GuideInstructionsPagesMixin(GuidePageContract):
    def instructions_page(
        self, message: PageMessage = None, error: PageMessage = None
    ) -> bytes:
        sets = self.store.list_instruction_sets()
        sections = ""
        for iset in sets:
            versions = ""
            for version in iset["versions"]:
                actions = ""
                if version["status"] == "upcoming":
                    actions += self.form(
                        f"/instructions/version/{version['id']}/activate",
                        "<label>Put in force by "
                        '<input name="actor" required></label> '
                        "<label>In-force date (YYYY-MM-DD; blank = "
                        'today) <input name="activated_date" '
                        'type="date"></label>',
                        "Put in force for batches attached from now",
                    )
                if version["status"] != "withdrawn":
                    actions += self.form(
                        f"/instructions/version/{version['id']}/withdraw",
                        "<label>Withdrawn by "
                        '<input name="actor" required></label> '
                        '<label>Why <input name="reason" required></label>',
                        "Withdraw (refused if a batch cites it)",
                    )
                versions += (
                    f"<li><strong>{esc(iset['name'])} version "
                    f"{version['version_no']}</strong> — "
                    f"{esc(version['status'])}"
                    + (
                        " (shown upcoming; not in force, and never "
                        "applied to earlier batches)"
                        if version["status"] == "upcoming"
                        else ""
                    )
                    + f"<br>{esc(version['text'])}"
                    + (
                        f"<br>Why this version: {esc(version['reason'])}"
                        if version["reason"]
                        else ""
                    )
                    + f"<br>Written by {esc(version['created_by'])} "
                    f"{esc(version['created_at'])}"
                    + (
                        f"<br>Put in force by "
                        f"{esc(version['activated_by'])} on "
                        + esc(version.get("activated_date") or version["activated_at"])
                        if version.get("activated_by")
                        else ""
                    )
                    + (
                        f"<br>Withdrawn by "
                        f"{esc(version['withdrawn_by'])} "
                        f"{esc(version['withdrawn_at'])}: "
                        f"{esc(version['withdraw_reason'])}"
                        if version.get("withdrawn_by")
                        else ""
                    )
                    + f"{actions}</li>"
                )
            sections += (
                f"<h2>{esc(iset['name'])}</h2><p>Labels: "
                f"{esc(', '.join(iset['label_set']))}. A version is "
                "never edited; a correction is a new version with its "
                "reason.</p><ul>"
                + versions
                + "</ul>"
                + self.form(
                    f"/instructions/{iset['id']}/version",
                    "<label>New version text "
                    '<textarea name="text" required></textarea></label> '
                    "<label>Why this version "
                    '<input name="reason" required></label> '
                    "<label>Written by "
                    '<input name="created_by" required></label>',
                    "Add upcoming version",
                )
            )
        body = (
            "<p>Instructions are yours: write them, version them, and "
            "attach a version to a batch before assigning. Batches "
            "keep citing the version they were worked under. "
            '<a href="/instructions.csv">Instructions CSV</a>, or '
            'open the <a href="/instructions/print">Printable '
            "labeling instructions sheet</a>. The "
            '<a href="/instructions/decisions/print">Printable '
            "instruction decisions</a> register "
            '(<a href="/instructions/decisions.csv">Instruction '
            "decisions CSV</a>) lists every recorded set creation "
            "and version addition, activation, and withdrawal, "
            "newest first. Median versions per instruction set: "
            f"{median_versions_per_instruction_set_text(sets)} "
            "(the middle version count per set, or the mean of "
            "the two middle counts for an even set count, each "
            "set weighted equally; NIST/SEMATECH e-Handbook "
            "1.3.5.1; with no instruction set it is undefined, "
            "never 0, and no typical version count is "
            "invented).</p>"
            + (sections or "<p>No instruction sets yet.</p>")
            + "<h2>New instruction set</h2>"
            + self.form(
                "/instructions",
                '<label>Name <input name="name" required></label> '
                "<label>Labels, comma separated "
                '<input name="label_set" required></label> '
                "<label>Version 1 text "
                '<textarea name="text" required></textarea></label> '
                "<label>Written by "
                '<input name="created_by" required></label>',
                "Create set with version 1 in force",
            )
        )
        return self.page("Labeling instructions", body, message, error)

    def instructions_csv(self) -> bytes:
        """Every instruction version as CSV: same sets and versions
        as the screen and the printed sheet, one row per version."""
        sets = self.store.list_instruction_sets()
        median_text = median_versions_per_instruction_set_text(sets)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "set",
                "labels",
                "version",
                "status",
                "text",
                "reason",
                "written_by",
                "detail",
                "median_versions_per_instruction_set",
            ]
        )
        for iset in sets:
            for version in iset["versions"]:
                if version["status"] == "withdrawn":
                    detail = f"withdrawn: {version['withdraw_reason']}"
                elif version["status"] == "in-force" and version.get("activated_by"):
                    when = version.get("activated_date") or version["activated_at"]
                    detail = f"put in force by {version['activated_by']} on {when}"
                else:
                    detail = ""
                writer.writerow(
                    [
                        _csv_cell(iset["name"]),
                        _csv_cell(", ".join(iset["label_set"])),
                        version["version_no"],
                        version["status"],
                        _csv_cell(version["text"]),
                        _csv_cell(version["reason"] or ""),
                        _csv_cell(version["created_by"]),
                        _csv_cell(detail),
                        median_text,
                    ]
                )
        return out.getvalue().encode()

    def instructions_print_page(self) -> bytes:
        """All instruction sets as a clean printed sheet: the same
        sets and versions as the screen and CSV, no form or
        navigation. Upcoming versions are named not in force and
        withdrawn ones keep their reason, so a printed copy never
        reads as the version batches cite."""
        sets = self.store.list_instruction_sets()
        median_text = median_versions_per_instruction_set_text(sets)
        versions = [v for iset in sets for v in iset["versions"]]
        counts = {
            status: sum(1 for v in versions if v["status"] == status)
            for status in ("in-force", "upcoming", "superseded", "withdrawn")
        }
        sections = ""
        for iset in sets:
            items = ""
            for version in iset["versions"]:
                detail = ""
                if version["reason"]:
                    detail += f"<br>Why this version: {esc(version['reason'])}"
                detail += (
                    f"<br>Written by {esc(version['created_by'])} "
                    f"{esc(version['created_at'])}"
                )
                if version["status"] == "in-force" and version.get("activated_by"):
                    when = version.get("activated_date") or version["activated_at"]
                    detail += (
                        f"<br>Put in force by {esc(version['activated_by'])} "
                        f"on {esc(when)}"
                    )
                if version["status"] == "upcoming":
                    detail += (
                        "<br>Upcoming: not in force, and never applied "
                        "to earlier batches."
                    )
                if version["status"] == "withdrawn":
                    detail += (
                        f"<br>withdrawn: {esc(version['withdraw_reason'])}"
                        f" (by {esc(version['withdrawn_by'])} "
                        f"{esc(version['withdrawn_at'])})"
                    )
                items += (
                    f"<li><strong>{esc(iset['name'])} version "
                    f"{version['version_no']}</strong> — "
                    f"{esc(version['status'])}<br>{esc(version['text'])}"
                    f"{detail}</li>"
                )
            sections += (
                f"<h2>{esc(iset['name'])}</h2><p>Labels: "
                f"{esc(', '.join(iset['label_set']))}.</p><ul>{items}</ul>"
            )
        if not sections:
            sections = "<p>No instruction sets yet.</p>"
        body = (
            print_head("Printable labeling instructions", "56rem")
            + f"""<p class="no-print"><a href="/instructions">Back to instructions</a>
<a href="/instructions.csv">Instructions CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable labeling instructions</h1>
<p>Every instruction set and version as recorded. Only the version
in force is cited by batches attached now; upcoming and withdrawn
versions are named as such.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Instruction sets {len(sets)}</td>
<td>Versions {len(versions)}</td></tr>
<tr><td>In force {counts["in-force"]}</td>
<td>Upcoming {counts["upcoming"]}</td></tr>
<tr><td>Superseded {counts["superseded"]}</td>
<td>Withdrawn {counts["withdrawn"]}</td></tr>
<tr><td>Median versions per instruction set: {median_text}</td>
<td>the middle version count per set, or the mean of the two
middle counts for an even set count, each set weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1); with no instruction set it
is undefined, never 0, and no typical version count is
invented</td></tr>
</table>
{sections}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
