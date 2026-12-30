"""Quality report (Markdown and JSON) for a delivered batch.

Measure sources (see docs/sources.md):
- Cohen's kappa: Cohen (1960), https://doi.org/10.1177/001316446002000104
- Krippendorff's alpha (nominal): Krippendorff (2011),
  https://repository.upenn.edu/asc_papers/43
"""

import datetime

from .export_common import _answer_text
from .export_formats import delivery_plan
from .export_quality_json import _agreement_lines as _agreement_lines
from .export_quality_json import _profile_lines as _profile_lines
from .export_quality_json import quality_report_json as quality_report_json
from .export_types import Excluded, ExportStore
from .store_delivery_types import DeliveryRow


def quality_report(
    store: ExportStore,
    batch_id: int,
    excluded: Excluded | None = None,
    generated_at: str | None = None,
    delivery_version: int | None = None,
) -> bytes:
    quality, deliverable, blocked = delivery_plan(store, batch_id)
    batch = quality["batch"]
    instructions = quality["instructions"]
    generated_at = generated_at or datetime.datetime.now(
        datetime.timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    if excluded is None:
        excluded = [
            {"external_id": s["item"]["external_id"], "reason": reason}
            for s, reason in blocked
        ]
    delivered = quality["items_total"] - len(excluded)
    shown_version = delivery_version
    if shown_version is None:
        shown_version = quality.get("current_delivery_version") or 1
    instructions = quality["instructions"]
    if instructions is None:
        instructions_text = "no instructions recorded for this batch"
    else:
        instructions_text = (
            f"{instructions['set_name']} version "
            f"{instructions['version_no']} "
            f"(written by {instructions['created_by']}): "
            f"{instructions['text']}"
        )
        citation = instructions.get("citation_correction")
        if citation:
            instructions_text += (
                f"; citation corrected: {citation['detail']} "
                f"(by {citation['actor']}); "
                "error patterns below cite the version each assignment "
                "worked under"
            )
        assignment_versions = instructions.get("assignment_versions")
        if assignment_versions:
            instructions_text += "; assignments cite " + ", ".join(
                f"{v['set_name']} version {v['version_no']}"
                for v in assignment_versions
            )
    lines = [
        f"# Quality report — {batch['name']}",
        "",
        f"- Batch created: {batch['created_at']}",
        f"- Report generated: {generated_at}",
        f"- Delivery version: {shown_version}",
        f"- Task type: {batch['task_type']}",
        f"- Label set: {', '.join(batch['label_set'])}",
        "- Instructions: " + instructions_text,
        f"- Tasks imported: {quality['items_total']}",
        f"- Tasks delivered: {delivered}",
        f"- Tasks excluded: {len(excluded)}",
        f"- Overlap (double-labeled tasks finished by both, original "
        f"answers): {quality['original']['double_finished']}",
        "",
    ]
    if excluded:
        lines.append("Excluded tasks, with reasons:")
        for entry in excluded:
            lines.append(f"- {entry['external_id']}: {entry['reason']}")
        lines.append("")
    single_tasks = quality.get("single_labeled_tasks", [])
    provenance = (
        quality.get("final_box_provenance")
        if batch["task_type"] == "detection"
        else quality["final_counts"]
    ) or {}
    single_line = (
        f"- Single-labeled (accepted by the QA lead): "
        f"{provenance.get('single-labeled', 0)}"
    )
    if single_tasks:
        single_line += (
            " (tasks " + ", ".join(t["external_id"] for t in single_tasks) + ")"
        )
    detection = batch["task_type"] == "detection"
    lines += [
        "## Final box sets" if detection else "## Final labels",
        "",
        f"- Agreed: {provenance.get('agreed', 0)}",
        f"- Adjudicated: {provenance.get('adjudicated', 0)}",
        single_line,
    ]
    for task in single_tasks:
        if detection:
            lines.append(
                f"  - Task {task['external_id']}: final box set "
                f"{_answer_text(task.get('final_annotations'))}, "
                f"labeled by {task['labeler_name']}, "
                f"accepted by {task['accepted_by']} — {task['reason']}"
            )
        else:
            lines.append(
                f"  - Task {task['external_id']}: final label "
                f"`{task['final_label']}`, labeled by {task['labeler_name']}, "
                f"accepted by {task['accepted_by']} — {task['reason']}"
            )
    if detection:
        lines.append(f"- Final box sets decided: {quality['final_box_sets_decided']}")
        for label, count in (quality["final_box_counts_by_label"] or {}).items():
            lines.append(f"- Final boxes `{label}`: {count}")
    else:
        for label, count in (quality["per_label_final"] or {}).items():
            lines.append(f"- Final label `{label}`: {count}")
    for reason, count in sorted(quality["no_final_counts"].items()):
        noun = "final box set" if detection else "final label"
        lines.append(f"- No {noun} ({reason}): {count}")
    lines += ["", "## Agreement", ""]
    lines += _agreement_lines("Original answers (before rework)", quality["original"])
    lines += _agreement_lines("Current answers (after rework)", quality)
    lines += [
        "Measures: Cohen's kappa — Cohen, J. (1960), "
        "https://doi.org/10.1177/001316446002000104; Krippendorff's alpha "
        "(nominal) — Krippendorff, K. (2011), "
        "https://repository.upenn.edu/asc_papers/43.",
        "",
        "## Disagreements and adjudication",
        "",
    ]
    original_disagreements = quality["original"]["disagreements"]
    if not original_disagreements:
        if batch["task_type"] == "detection":
            lines.append(
                "No disagreements in the original answers "
                f"(exact box-set match "
                f"{quality['original']['exact_box_set_matched']}/"
                f"{quality['original']['exact_box_set_compared']})."
            )
        else:
            lines.append(
                "No disagreements in the original answers "
                f"({quality['original']['raw_agreed']}/"
                f"{quality['original']['raw_compared']} agreed)."
            )
    for state in original_disagreements:
        answers = ", ".join(
            f"{s['labeler_name']}: "
            f"{s['original_label'] or _answer_text(s['original_annotations'])}"
            for s in state["all_submissions"]
        )
        lines.append(f"- Task {state['item']['external_id']}: {answers}")
        if state["adjudication"]:
            adj = state["adjudication"]
            lines.append(
                f"  - Final: "
                f"{adj['final_label'] or _answer_text(adj['final_annotations'])}"
                f" by {adj['adjudicator']} "
                f"at {adj['updated_at']} — {adj['reason']}"
            )
        else:
            lines.append("  - Not adjudicated yet.")
    lines += ["", "## Per-labeler profile", ""]
    lines += _profile_lines(
        "Original answers (before rework)",
        quality["per_labeler_original"],
        batch["task_type"],
        quality.get("final_box_sets_decided"),
    )
    lines += _profile_lines(
        "Current answers (after rework)",
        quality["per_labeler"],
        batch["task_type"],
        quality.get("final_box_sets_decided"),
    )
    patterns = store.error_patterns(batch_id=batch_id)
    lines += ["## Repeated errors and recorded causes", ""]
    if patterns["note"]:
        lines.append(f"- {patterns['note']}")
    lines.append(
        f"- Errors (original answer differs from agreed/adjudicated "
        f"final): {patterns['total_errors']}; uncategorised: "
        f"{patterns['uncategorised']}. Causes are the QA lead's own "
        "taxonomy; the program records no diagnosis of its own."
    )
    for pattern in patterns["patterns"]:
        lines.append(
            f"- {pattern['labeler_name']} chose `{pattern['chose']}` "
            f"where the final was `{pattern['final']}` "
            f"({pattern['instruction_label']}): {pattern['count']} "
            f"error(s), tasks {', '.join(pattern['task_ids'])}; "
            f"cause: {pattern['cause'] or 'uncategorised'}"
            + (
                "; adjudication reasons: " + " | ".join(pattern["reasons"])
                if pattern["reasons"]
                else ""
            )
        )
    for cause_entry in patterns["cause_counts"]:
        lines.append(
            f"- Cause count: {cause_entry['cause']} x {cause_entry['labeler_name']} "
            f"x {cause_entry['instruction_label']}: {cause_entry['count']}"
        )
    lines.append("")
    lines += ["## Corrections to delivered finals", ""]
    if not quality.get("corrections"):
        lines.append(
            "No delivered final has been corrected. Delivery files "
            "and this report are frozen snapshots, recorded with "
            "their SHA-256; a correction creates a new version "
            "beside them and never rewrites them."
        )
    for correction in quality.get("corrections", []):
        previous = (
            f"`{correction['previous_label']}`"
            if correction["previous_label"] is not None
            else _answer_text(correction["previous_annotations"])
        )
        new = (
            f"`{correction['new_label']}`"
            if correction["new_label"] is not None
            else _answer_text(correction["new_annotations"])
        )
        lines.append(
            f"- Task {correction['external_id']}: {previous} "
            f"({correction['previous_provenance']}, by "
            f"{correction['previous_by']} — "
            f"{correction['previous_reason']}) -> {new} "
            f"(adjudicated), delivery version "
            f"{correction['previous_version_no']} -> "
            f"{correction['version_no']}, status "
            f"{correction['status']}, corrected by "
            f"{correction['corrected_by']} at "
            f"{correction['created_at']}. New fact: "
            f"{correction['new_fact']} Reason: {correction['reason']}"
        )
        if correction["status"] == "withdrawn":
            lines.append(
                f"  - Withdrawn by {correction['withdrawn_by']} at "
                f"{correction['withdrawn_at']}: "
                f"{correction['withdraw_reason']} Version "
                f"{correction['previous_version_no']} is current again."
            )
        diff_lines = correction["diff"].get("lines")
        if isinstance(diff_lines, list):
            for line in diff_lines:
                lines.append(f"  - Diff: {line}")
        old_files: dict[str, DeliveryRow] = {}
        for d in store.list_deliveries(batch_id):
            if d["version_no"] == correction["previous_version_no"]:
                old_files[d["format"]] = d
        for fmt in sorted(old_files):
            d = old_files[fmt]
            lines.append(
                f"  - Frozen version "
                f"{correction['previous_version_no']} {fmt} "
                f"{d['filename']} SHA-256 {d['sha256']}"
            )
    lines.append("")
    lines += ["## Work sent back", ""]
    if not quality["rework"]:
        lines.append("No work was sent back. 0 still open.")
    else:
        summary = (
            f"{quality['rework_sent_back']} sent back, "
            f"{quality['rework_reworked']} reworked, "
            f"{quality['rework_still_open']} still open"
        )
        if quality["rework_recalled"]:
            summary += f", {quality['rework_recalled']} recalled"
        lines.append(summary + ".")
        lines.append("")
    for row in quality["rework"]:
        if row["outcome"] == "recalled":
            outcome = (
                f"send-back recalled at {row['recalled_at']}; "
                "no rework answer was given"
            )
        elif row["outcome"] == "reworked":
            if row["rework_answer_label"] is not None:
                answer = f"`{row['rework_answer_label']}`"
            else:
                answer = _answer_text(row["rework_answer_annotations"])
            outcome = f"reworked at {row['resolved_at']}; rework answer: {answer}"
        else:
            outcome = "still open; no rework answer yet"
        lines.append(
            f"- Task {row['external_id']} back to {row['labeler_name']} "
            f"by {row['requested_by']} at {row['created_at']}: "
            f"{row['reason']} — {outcome}"
        )
    lines.append("")
    return "\n".join(lines).encode("utf-8")
