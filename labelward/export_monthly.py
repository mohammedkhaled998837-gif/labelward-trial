"""Monthly report (Markdown and JSON) over a period of batches.

The median finals per batch beside the finals total is the
middle batch final count in the chosen period (the mean of the
two middle counts for an even batch count), each batch weighted
equally including one holding no finals, after the
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
Measures of Location. A period with no batch has an undefined
median, never 0, and no typical batch size is invented; JSON
carries the same number as `median_batch_finals`. The median
unlabeled per batch beside it is the same middle count over
each batch's unlabeled tasks, each batch weighted equally
including one holding none; undefined with no batch in the
period, and no typical unlabeled count is set; JSON carries it
as `median_batch_unlabeled`.
The median submitted per labeler beside the labeler rows is the middle
submitted count among the period's labeler rows (the mean of
the two middle counts for an even labeler count), each labeler
weighted equally including one who submitted none, after the
same section; a period with no labeler row has an undefined
median, never 0, no typical submitted count is invented, and
JSON carries the same number as
`median_submitted_per_labeler`.
"""

import datetime
import json

from .export_common import _answer_text, _fmt_measure, _fmt_rate, _signed
from .export_quality import _agreement_lines
from .export_types import ExportStore
from .store_common import DETECTION_AGREEMENT_NOTE


def monthly_report(
    store: ExportStore,
    start: str,
    end: str,
    generated_at: str | None = None,
) -> bytes:
    """Monthly report (MD): batch rows, then totals that sum them."""
    month = store.month(start, end)
    totals = month["totals"]
    generated_at = generated_at or datetime.datetime.now(
        datetime.timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        f"# Monthly report — {start} to {end}",
        "",
        f"- Report generated: {generated_at}",
        "- A batch belongs to this period by its creation date "
        "(the QA lead chose the period).",
        f"- Batches in period: {len(month['batches'])}",
        f"- Imported {totals['imported']} = delivered "
        f"{totals['delivered']} + ready {totals['ready']} "
        f"+ excluded {totals['excluded']} + "
        f"unlabeled {totals['unlabeled']}",
        f"- Finals {totals['final_total']}: "
        + ", ".join(
            f"{name} {totals['final_counts'].get(name, 0)}"
            for name in ("agreed", "adjudicated", "single-labeled")
        ),
        "- Final labels: "
        + (
            ", ".join(
                f"`{label}` {count}"
                for label, count in sorted(totals["per_label_final"].items())
            )
            or "none"
        ),
        "- Median finals per batch: "
        + (
            "undefined"
            if month["median_batch_finals"] is None
            else f"{month['median_batch_finals']:.2f}"
        ),
        "- Median unlabeled per batch: "
        + (
            "undefined"
            if month["median_batch_unlabeled"] is None
            else f"{month['median_batch_unlabeled']:.2f}"
        ),
        f"- Delivery versions recorded: {totals['delivery_versions']}",
        "- Final labels then -> now (delta), after corrections to "
        "delivered finals: "
        + (
            ", ".join(
                f"{label} {month['totals_then']['per_label_final'].get(label, 0)}"
                f" -> {count} "
                f"({_signed(month['totals_delta']['per_label_final'].get(label, 0))})"
                for label, count in sorted(totals["per_label_final"].items())
            )
            or "none"
        ),
        f"- Send-backs: {totals['rework_sent_back']} sent, "
        f"{totals['rework_reworked']} reworked, "
        f"{totals['rework_recalled']} recalled, "
        f"{totals['rework_still_open']} still open",
        "",
        "## Batches",
        "",
    ]
    for batch in month["batches"]:
        instructions = batch["instructions"]
        if instructions is None:
            instructions_text = "none recorded"
        else:
            instructions_text = ", ".join(
                f"{v['set_name']} version {v['version_no']}"
                for v in instructions.get("assignment_versions", [])
            ) or (f"{instructions['set_name']} version {instructions['version_no']}")
        lines.append(
            f"- {batch['name']} ({batch['task_type']}, created "
            f"{batch['created_at']}): imported {batch['imported']} = "
            f"delivered {batch['delivered']} + ready {batch['ready']} + excluded "
            f"{batch['excluded']} + unlabeled {batch['unlabeled']}; "
            f"finals {batch['final_total']}; instructions "
            + instructions_text
            + f"; delivery versions "
            f"{batch['delivery_versions']}; send-backs "
            f"{batch['rework_sent_back']} sent, "
            f"{batch['rework_reworked']} reworked, "
            f"{batch['rework_still_open']} still open"
        )
        for title, agreement in (
            ("original", batch["agreement_original"]),
            ("current", batch["agreement_current"]),
        ):
            if agreement["task_type"] == "detection":
                lines.append(
                    f"  - Agreement ({title}): {DETECTION_AGREEMENT_NOTE} "
                    f"Double-labeled finished by both: "
                    f"{agreement['double_finished']}; exact box-set "
                    f"match {agreement['exact_box_set_matched']}/"
                    f"{agreement['exact_box_set_compared']}"
                )
            else:
                lines.append(
                    f"  - Agreement ({title}): raw "
                    f"{_fmt_rate(agreement['raw_agreed'], agreement['raw_compared'])}; "
                    "alpha "
                    f"{_fmt_measure(agreement['alpha'], agreement['raw_compared'])}"
                )
                for pair in agreement["pairwise"]:
                    lines.append(
                        f"    - kappa {pair['labeler_a']} vs "
                        f"{pair['labeler_b']}: "
                        f"{_fmt_measure(pair['kappa'], pair['compared'])} "
                        f"(agreed {pair['agreed']}/{pair['compared']})"
                    )
    if not month["batches"]:
        lines.append("- No batches were created in this period.")
    lines += [
        "",
        "## Projects",
        "",
        "Project grouping is the QA lead's named answer at "
        "import; No project counts as Unassigned. Rows plus "
        "Unassigned sum to Total exactly; detection delivered "
        "is a count, never pooled into agreement.",
        "",
    ]
    for row in month.get("project_split") or []:
        lines.append(
            f"- {row['project']}: imported {row['imported']} = "
            f"delivered {row['delivered']} + ready {row.get('ready', 0)} + excluded "
            f"{row['excluded']} + unlabeled {row['unlabeled']}; "
            f"detection delivered {row['detection_delivered']}; "
            f"classification finals {row['classification_finals']} "
            f"(agreed {row['finals_agreed']}, adjudicated "
            f"{row['finals_adjudicated']}, single "
            f"{row['finals_single']}); final labels "
            + (
                ", ".join(f"{k} {v}" for k, v in sorted(row["per_label_final"].items()))
                or "none"
            )
            + f"; agreed original {row['agreed_original']}/"
            f"{row['compared_original']}"
            + (f" ({row['agreement_note']})" if row.get("agreement_note") else "")
        )
    lines += ["", "## Corrections to delivered finals", ""]
    if not month.get("corrections"):
        lines.append(
            "No delivered final was corrected in this period. Old "
            "delivery files and reports are frozen snapshots; a "
            "correction is a new version beside them, shown here as "
            "then -> now (delta), never a silent restatement."
        )
    for correction in month.get("corrections", []):
        previous = correction["previous_label"] or _answer_text(
            correction["previous_annotations"]
        )
        lines.append(
            f"- {correction['batch_name']} task "
            f"{correction['external_id']}: "
            f"{previous} "
            f"({correction['previous_provenance']}) -> "
            f"{correction['new_label'] or _answer_text(correction['new_annotations'])} "
            f"(adjudicated), delivery version "
            f"{correction['previous_version_no']} -> "
            f"{correction['version_no']}, status "
            f"{correction['status']}, corrected by "
            f"{correction['corrected_by']}. New fact: "
            f"{correction['new_fact']} Reason: {correction['reason']}"
        )
        if correction["status"] == "withdrawn":
            lines.append(
                f"  - Withdrawn by {correction['withdrawn_by']}: "
                f"{correction['withdraw_reason']} Then equals now "
                "again; the withdrawn version stays on record."
            )
        diff_lines = correction["diff"].get("lines")
        if isinstance(diff_lines, list):
            for line in diff_lines:
                lines.append(f"  - Diff: {line}")
    lines += ["", "## Pooled agreement", ""]
    if month["pooled_note"]:
        lines.append(f"- {month['pooled_note']}")
    if month["pooled"] is not None:
        for title, pooled in (
            ("Original answers", month["pooled_original"]),
            ("Current answers", month["pooled"]),
        ):
            if pooled is not None:
                lines += _agreement_lines(title, pooled)
    patterns = month.get("error_patterns") or {}
    lines += ["## Repeated errors and recorded causes", ""]
    if patterns.get("note"):
        lines.append(f"- {patterns['note']}")
    lines.append(
        f"- Errors: {patterns.get('total_errors', 0)}; "
        f"uncategorised: {patterns.get('uncategorised', 0)}"
    )
    for entry in patterns.get("cause_counts", []):
        lines.append(
            f"- {entry['cause']} x {entry['labeler_name']} x "
            f"{entry['instruction_label']}: {entry['count']}"
        )
    lines += ["", "## Training", ""]
    if not month.get("training_sessions"):
        lines.append("- No training sessions were created in this period.")
    for session in month.get("training_sessions", []):
        bar = (
            "bar met"
            if session["bar_met"]
            else "bar not met"
            if session["bar_met"] is False
            else "bar not judged yet (set incomplete)"
        )
        lines.append(
            f"- {session['name']} for {session['labeler_name']} "
            f"({session['status']}; attendance "
            f"{session['attended_at'] or 'not recorded'}): before "
            f"{session['before_matched']}/{session['before_compared']}, "
            f"after {session['after_matched']}/"
            f"{session['after_answered']} of {session['total']} "
            f"exercises; bar {session['bar_name']} "
            f"{session['bar_percent']:.2f}% — {bar}. Training answers "
            "are not production answers."
        )
    lines.append("")
    lines += ["## Labelers in this period", ""]
    lines.append(
        "- Median submitted per labeler: "
        + (
            "undefined"
            if month["median_submitted_per_labeler"] is None
            else f"{month['median_submitted_per_labeler']:.2f}"
        )
        + " (the middle submitted count among this period's "
        "labeler rows, the mean of the two middle counts for an "
        "even labeler count, each labeler weighted equally "
        "including one who submitted none, after the "
        "NIST/SEMATECH e-Handbook of Statistical Methods, "
        "1.3.5.1 Measures of Location; undefined with no "
        "labeler row in the period, and no typical submitted "
        "count is set)"
    )
    for person in month["per_labeler"]:
        standing = person["status"]
        if person["status"] == "left":
            standing = f"left {person['left_at']}: {person['left_reason']}"
        matched_original = _fmt_rate(
            person["matched_final_original"], person["compared_final_original"]
        )
        lines.append(
            f"- {person['name']} ({standing}; joined "
            f"{person['joined_at']}): batches {person['batches']}, "
            f"assignments {person['assignments']}, submitted "
            f"{person['submitted']}, pending {person['pending']}, "
            f"cancelled {person['cancelled']}; matches final "
            f"(original) {matched_original}; "
            f"matches final (current) "
            f"{_fmt_rate(person['matched_final'], person['compared_final'])}; "
            f"send-backs {person['rework_sent_back']} sent, "
            f"{person['rework_reworked']} reworked, "
            f"{person['rework_still_open']} still open"
        )
    if not month["per_labeler"]:
        lines.append("- No labeler worked on a batch in this period.")
    lines.append("")
    return ("\n".join(lines)).encode("utf-8")


def monthly_report_json(store: ExportStore, start: str, end: str) -> bytes:
    month = store.month(start, end)
    return json.dumps(month, ensure_ascii=False, indent=2).encode("utf-8")
