"""Printable batch summary: one set of rows for page and CSV.

The print screen and this export read the same batch row and
quality report the batch screen already shows, so the paper copy
can never disagree with the screen. A share with nothing behind
it stays undefined, never 0, and the program invents no threshold
for what the numbers should be.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from decimal import Decimal
from typing import TypedDict

from .csv_writer import csv_writer
from .store_batches_types import BatchRow
from .store_common import DETECTION_FINAL_MATCH_NOTE, _csv_cell
from .store_quality_agreement import LabelerProfileRow
from .store_quality_types import QualityReportRow


class BatchSummary(TypedDict):
    """The summary rows both renderings share."""

    identity: list[tuple[str, str]]
    progress: list[tuple[str, str]]
    label_rows: list[tuple[str, int]]
    labeler_rows: list[LabelerProfileRow]
    csv_rows: list[tuple[str, str, str, str]]


def _percent(part: int, whole: int) -> str:
    if not whole:
        return "undefined"
    return f"{part / whole * 100:.1f}%"


def median_finals_per_label(
    label_rows: Sequence[tuple[str, int]],
) -> Decimal | None:
    """Median finals per label: the middle per-label final count,
    or the mean of the two middle counts for an even number of
    labels (NIST/SEMATECH e-Handbook 1.3.5.1). Every label in the
    batch label set counts once, including a label with a real 0
    finals; with no labels the median is undefined, never 0."""
    counts = sorted(count for _label, count in label_rows)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Decimal(counts[middle])
    return (Decimal(counts[middle - 1]) + Decimal(counts[middle])) / 2


def median_finals_per_label_text(
    label_rows: Sequence[tuple[str, int]],
) -> str:
    median = median_finals_per_label(label_rows)
    return "undefined" if median is None else format(median, ".2f")


def label_final_rows(
    batch: BatchRow, quality: QualityReportRow, detection: bool
) -> list[tuple[str, int]]:
    per_label = (
        quality.get("final_box_counts_by_label")
        if detection
        else quality.get("per_label_final")
    ) or {}
    return [(label, per_label.get(label, 0)) for label in batch["label_set"]]


def final_counts_total(
    batch: BatchRow, quality: QualityReportRow
) -> tuple[bool, str, dict[str, int], int]:
    """Whether the batch is detection, the final noun, and the
    final counts and total from the fields that carry them:
    detection finals live in final_box_provenance/decided, never
    in the classification final_counts/final_total."""
    detection = batch["task_type"] == "detection"
    final_noun = "Final box sets" if detection else "Final labels"
    final_counts = (
        (quality.get("final_box_provenance") or {})
        if detection
        else quality["final_counts"]
    )
    final_total = (
        (quality.get("final_box_sets_decided") or 0)
        if detection
        else quality["final_total"]
    )
    return detection, final_noun, final_counts, final_total


def batch_summary(batch: BatchRow, quality: QualityReportRow) -> BatchSummary:
    detection, final_noun, final_counts, final_total = final_counts_total(
        batch, quality
    )
    tasks = quality["items_total"]
    provenance = (
        f"agreed {final_counts.get('agreed', 0)}, "
        f"adjudicated {final_counts.get('adjudicated', 0)}, "
        f"single-labeled {final_counts.get('single-labeled', 0)}"
    )
    if detection:
        compared = quality["exact_box_set_compared"]
        agreed = quality["exact_box_set_matched"]
        agreement_label = "Exact box-set agreement"
    else:
        compared = quality["raw_compared"]
        agreed = quality["raw_agreed"]
        agreement_label = "Agreement"
    if compared:
        agreement = (
            f"{agreed} agreed of {compared} compared ({_percent(agreed, compared)})"
        )
    else:
        agreement = "undefined (nothing compared yet)"
    alpha = quality["alpha"]
    if alpha is not None:
        alpha_text = f"{alpha:.4f}"
    elif compared:
        alpha_text = f"undefined (no variation over {compared} compared tasks)"
    else:
        alpha_text = "undefined (nothing compared yet)"
    no_final = tasks - final_total
    no_final_reasons = "; ".join(
        f"{reason}: {count}"
        for reason, count in sorted(quality["no_final_counts"].items())
    )
    attached = quality.get("instructions")
    instructions = (
        f"{attached['set_name']} version {attached['version_no']}"
        if attached
        else "No instructions recorded for this batch."
    )
    bar = batch["quality_bar_percent"]
    if detection:
        quality_bar = (
            "No quality bar applies to this batch: a bar is a percent "
            f"match with the final label, and {DETECTION_FINAL_MATCH_NOTE}."
        )
    elif bar is not None:
        quality_bar = (
            f"{bar:.2f}% match with the final label, "
            f"set by {batch['quality_bar_set_by']}"
        )
    else:
        quality_bar = "none set — no automatic send-back"
    delivery_version = quality.get("current_delivery_version")
    delivery = (
        f"Delivery version {delivery_version}"
        if delivery_version is not None
        else "No delivery yet"
    )
    if batch.get("archived_at"):
        archived = (
            f"Archived {batch['archived_at']} by "
            f"{batch.get('archived_by') or ''}: "
            f"{batch.get('archive_reason') or ''}"
        )
    else:
        archived = "Not archived"
    overlap = batch["overlap_count"]
    identity = [
        ("Batch type", batch["task_type"]),
        ("Project", batch.get("project_name") or "Unassigned (No project)"),
        ("Labels", ", ".join(batch["label_set"])),
        ("Created", f"{batch['created_at']} from {batch['source_format']}"),
        (
            "Overlap chosen",
            str(overlap) if overlap is not None else "not chosen yet",
        ),
        ("Archived", archived),
        ("Instructions", instructions),
        ("Quality bar", quality_bar),
        ("Delivery", delivery),
    ]
    label_rows = label_final_rows(batch, quality, detection)
    median_text = median_finals_per_label_text(label_rows)
    progress = [
        ("Tasks", str(tasks)),
        (
            final_noun,
            f"{final_total} of {tasks} ({_percent(final_total, tasks)})",
        ),
        ("Median finals per label", median_text),
        ("Final provenance", provenance),
        (
            "Tasks with no final",
            str(no_final) + (f" ({no_final_reasons})" if no_final_reasons else ""),
        ),
        (agreement_label, agreement),
        ("Krippendorff's alpha", alpha_text),
        ("Open rework", str(len(quality["open_rework"]))),
    ]
    labeler_rows = quality["per_labeler"]
    csv_rows: list[tuple[str, str, str, str]] = [
        ("identity", label.lower().replace(" ", "_"), value, "")
        for label, value in identity
    ]
    csv_rows += [
        ("summary", "tasks", str(tasks), ""),
        (
            "summary",
            "final_labels",
            str(final_total),
            f"{final_total} of {tasks} ({_percent(final_total, tasks)}); {provenance}",
        ),
        (
            "summary",
            "median_finals_per_label",
            "" if median_text == "undefined" else median_text,
            "middle per-label final count over every label in the "
            "label set, a label with no finals counting a real 0; "
            "undefined with no labels, never 0 (median definition: "
            "NIST/SEMATECH e-Handbook 1.3.5.1)",
        ),
        ("summary", "tasks_with_no_final", str(no_final), no_final_reasons),
        (
            "summary",
            "agreement",
            f"{agreed}/{compared}",
            agreement,
        ),
        ("summary", "krippendorff_alpha", alpha_text, ""),
        ("summary", "open_rework", str(len(quality["open_rework"])), ""),
    ]
    csv_rows += [
        ("label", label, str(count), "final labels with this label")
        for label, count in label_rows
    ]
    csv_rows += [
        (
            "labeler",
            row["name"],
            str(row["assigned"]),
            f"assigned {row['assigned']}; submitted {row['submitted']}; "
            f"pending {row['pending']}; rework {row['rework']}; "
            f"cancelled {row['cancelled']}",
        )
        for row in labeler_rows
    ]
    return {
        "identity": identity,
        "progress": progress,
        "label_rows": label_rows,
        "labeler_rows": labeler_rows,
        "csv_rows": csv_rows,
    }


def batch_summary_csv(batch: BatchRow, quality: QualityReportRow) -> bytes:
    summary = batch_summary(batch, quality)
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(["section", "batch", "name", "value", "detail"])
    for section, name, value, detail in summary["csv_rows"]:
        writer.writerow(
            [
                section,
                _csv_cell(batch["name"]),
                _csv_cell(name),
                _csv_cell(value),
                _csv_cell(detail),
            ]
        )
    return out.getvalue().encode("utf-8")
