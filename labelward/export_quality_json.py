"""Quality report JSON and its agreement/profile lines."""

import datetime
import json

from .export_common import _fmt_measure, _fmt_rate
from .export_formats import delivery_plan
from .export_types import Excluded, ExportStore, Row
from .store_common import (
    DETECTION_AGREEMENT_NOTE,
    DETECTION_FINAL_MATCH_NOTE,
)
from .store_periods_month_types import AgreementSummaryRow
from .store_quality_agreement import AgreementRow, LabelerProfileRow


def _agreement_lines(
    title: str, agreement: AgreementRow | AgreementSummaryRow
) -> list[str]:
    lines = [f"### {title}", ""]
    lines.append(
        f"- Double-labeled tasks finished by both: {agreement['double_finished']}"
    )
    if agreement.get("task_type") == "detection":
        lines.append(f"- {DETECTION_AGREEMENT_NOTE}")
        lines.append(
            "- Exact box-set match (identical box sets only; not an "
            "agreement measure): "
            f"{agreement['exact_box_set_matched']}/"
            f"{agreement['exact_box_set_compared']}"
        )
        lines.append("")
        return lines
    if agreement["raw_compared"]:
        lines.append(
            "- Raw agreement: "
            f"{_fmt_rate(agreement['raw_agreed'], agreement['raw_compared'])}"
        )
    else:
        lines.append(
            "- Raw agreement: no agreement measurable yet "
            "(0 double-labeled tasks finished by both)"
        )
    for pair in agreement["pairwise"]:
        lines.append(
            f"- Cohen's kappa, {pair['labeler_a']} vs {pair['labeler_b']}: "
            f"{_fmt_measure(pair['kappa'], pair['compared'])} "
            f"(agreed {pair['agreed']}/{pair['compared']})"
        )
    lines.append(
        "- Krippendorff's alpha (nominal), all labelers: "
        f"{_fmt_measure(agreement['alpha'], agreement['raw_compared'])}"
    )
    spans = agreement.get("span_agreement")
    if spans and spans["tasks_compared"]:
        lines.append(
            f"- Text span agreement over {spans['tasks_compared']} "
            "double-labeled task(s) with spans (exact = same label and "
            "offsets; partial credit = overlap/union, no threshold; "
            "median credited rate = middle pair credited rate, "
            "NIST/SEMATECH e-Handbook 1.3.5.1): "
            f"{_fmt_measure(spans['median_credited_rate'], len(spans['pairs']))}"
        )
        for span_pair in spans["pairs"]:
            lines.append(
                f"  - {span_pair['labeler_a']} vs {span_pair['labeler_b']}: "
                f"spans {span_pair['spans_a']} vs {span_pair['spans_b']}, "
                f"exact {span_pair['exact']}, partial {span_pair['partial_pairs']} "
                f"(credit {span_pair['partial_credit']:.4f}), unmatched "
                f"{span_pair['unmatched_a']} vs {span_pair['unmatched_b']}, "
                f"exact rate {_fmt_measure(span_pair['exact_rate'], 1)}, "
                f"exact Jaccard "
                f"{_fmt_measure(span_pair['exact_jaccard'], 1)}, "
                f"credited rate {_fmt_measure(span_pair['credited_rate'], 1)}"
            )
        for person in spans["per_labeler"]:
            lines.append(
                f"  - {person['name']}: spans {person['spans']}, "
                f"exact {person['exact']}, partial "
                f"{person['partial_pairs']} "
                f"(credit {person['partial_credit']:.4f}), unmatched "
                f"{person['unmatched']}, credited share "
                f"{_fmt_measure(person['credited_share'], 1)}"
            )
    lines.append("")
    return lines


def _profile_lines(
    title: str,
    profiles: list[LabelerProfileRow],
    task_type: str = "classification",
    final_box_sets_decided: int | None = None,
) -> list[str]:
    lines = [f"### {title}", ""]
    for p in profiles:
        if task_type == "detection":
            lines.append(
                f"- {p['name']}: labeled {p['submitted']}, "
                f"pending {p['pending']}, in rework {p['rework']}, "
                f"cancelled {p['cancelled']}; "
                f"{DETECTION_FINAL_MATCH_NOTE}; "
                f"final box sets decided: {final_box_sets_decided}"
            )
            continue
        match = (
            _fmt_rate(p["matched_final"], p["compared_with_final"])
            if p["compared_with_final"]
            else "no final labels to compare against yet"
        )
        lines.append(
            f"- {p['name']}: labeled {p['submitted']}, pending {p['pending']}, "
            f"in rework {p['rework']}, cancelled {p['cancelled']}; "
            f"matches final label {match}"
        )
        for confusion in p["confusion"]:
            task_ids = confusion.get("task_ids") or []
            where = ""
            if len(task_ids) == 1:
                where = f" (task {task_ids[0]})"
            elif task_ids:
                where = f" (tasks {', '.join(task_ids)})"
            lines.append(
                f"  - chose `{confusion['chose']}` {confusion['count']} "
                f"time(s) when the final label was `{confusion['final']}`"
                f"{where}"
            )
    lines.append("")
    return lines


def quality_report_json(
    store: ExportStore,
    batch_id: int,
    excluded: Excluded | None = None,
    delivery_version: int | None = None,
) -> bytes:
    quality, deliverable, blocked = delivery_plan(store, batch_id)
    if excluded is None:
        excluded = [
            {"external_id": s["item"]["external_id"], "reason": reason}
            for s, reason in blocked
        ]

    def agreement_payload(agreement: AgreementRow) -> Row:
        detection = agreement.get("task_type") == "detection"
        return {
            "task_type": agreement.get("task_type"),
            "agreement_measures_computed": not detection,
            "agreement_measures_note": (
                DETECTION_AGREEMENT_NOTE if detection else None
            ),
            "exact_box_set_match": (
                {
                    "matched": agreement["exact_box_set_matched"],
                    "compared": agreement["exact_box_set_compared"],
                }
                if detection
                else None
            ),
            "double_finished": agreement["double_finished"],
            "raw_agreed": agreement["raw_agreed"],
            "raw_compared": agreement["raw_compared"],
            "raw_agreement": agreement["raw_agreement"],
            "pairwise_kappa": agreement["pairwise"],
            "krippendorff_alpha_nominal": agreement["alpha"],
            "span_agreement": agreement["span_agreement"],
            "disagreement_task_ids": [
                s["item"]["external_id"] for s in agreement["disagreements"]
            ],
        }

    payload = {
        "batch": quality["batch"]["name"],
        "delivery_version": (
            delivery_version
            if delivery_version is not None
            else (quality.get("current_delivery_version") or 1)
        ),
        "corrections": quality.get("corrections", []),
        "batch_created_at": quality["batch"]["created_at"],
        "instructions": quality["instructions"],
        "error_patterns": store.error_patterns(batch_id=batch_id),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "tasks_imported": quality["items_total"],
        "tasks_delivered": quality["items_total"] - len(excluded),
        "tasks_excluded": excluded,
        "final_counts": quality["final_counts"],
        "single_labeled_tasks": quality.get("single_labeled_tasks", []),
        "per_label_final": quality["per_label_final"],
        "final_box_counts_by_label": quality.get("final_box_counts_by_label"),
        "final_box_provenance": quality.get("final_box_provenance"),
        "final_box_sets_decided": quality.get("final_box_sets_decided"),
        "per_labeler_final_match_computed": (
            quality["batch"]["task_type"] != "detection"
        ),
        "per_labeler_final_match_note": (
            DETECTION_FINAL_MATCH_NOTE
            if quality["batch"]["task_type"] == "detection"
            else None
        ),
        "no_final_counts": quality["no_final_counts"],
        "agreement_original": agreement_payload(quality["original"]),
        "agreement_current": agreement_payload(quality),
        "per_labeler_original": quality["per_labeler_original"],
        "per_labeler_current": quality["per_labeler"],
        # final_annotations stays in: for box work it is the final
        # itself, and final_label alone would read as null with no
        # record of what was decided.
        "adjudications": quality["adjudications"],
        "rework": quality["rework"],
        "rework_sent_back": quality["rework_sent_back"],
        "rework_reworked": quality["rework_reworked"],
        "rework_recalled": quality["rework_recalled"],
        "rework_still_open": quality["rework_still_open"],
        "sources": {
            "cohens_kappa": "Cohen (1960) https://doi.org/10.1177/001316446002000104",
            "krippendorff_alpha_nominal": (
                "Krippendorff (2011) https://repository.upenn.edu/asc_papers/43"
            ),
            "label_studio_json": "https://labelstud.io/guide/export.html",
            "coco_json": "https://cocodataset.org/dataset/format-data.htm",
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
