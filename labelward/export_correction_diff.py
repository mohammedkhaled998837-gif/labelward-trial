"""Correction diff and validation for a delivered final label."""

import calendar
from collections.abc import Sequence

from .export_common import _answer_text, _fmt_measure, _fmt_rate, _signed
from .export_types import ExportStore, Row
from .store_admin_types import AdminItemStateRow
from .store_batches_types import BatchRow, ItemRow
from .store_common import (
    DETECTION_AGREEMENT_NOTE,
    DETECTION_FINAL_MATCH_NOTE,
    Annotation,
    StoreError,
    check_no_control_chars,
)
from .store_quality_agreement import FinalRow


def _month_period(batch: BatchRow) -> tuple[str, str]:
    created = batch.get("recorded_date") or (batch["created_at"] or "")[:10]
    year, month = int(created[:4]), int(created[5:7])
    last = calendar.monthrange(year, month)[1]
    return (f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last:02d}")


def _final_text(final: FinalRow | None) -> str:
    if not final:
        return "none"
    label = final.get("label")
    return label if label is not None else _answer_text(final.get("annotations"))


def _correction_diff(
    store: ExportStore,
    clone: ExportStore,
    batch: BatchRow,
    item: ItemRow,
    previous_final: FinalRow | None,
    new_annotations: list[Annotation],
) -> Row:
    before_q = store.quality(batch["id"])
    after_q = clone.quality(batch["id"])
    period = _month_period(batch)
    before_m = store.month(*period)
    after_m = clone.month(*period)
    detection = batch["task_type"] == "detection"
    new_final = clone.item_state(item["id"])["final"]
    if new_final is None:
        raise StoreError(
            "the corrected final could not be read back; nothing was changed"
        )
    lines = [
        f"Task {item['external_id']} final: "
        f"{_final_text(previous_final)} "
        f"({previous_final['provenance'] if previous_final else 'none'})"
        f" -> {_final_text(new_final)} ({new_final['provenance']})"
    ]
    batch_delta: Row = {"per_label_final": {}, "final_counts": {}, "profiles": {}}
    month_delta: Row = {"per_label_final": {}, "final_counts": {}, "profiles": {}}
    for provenance in ("agreed", "adjudicated", "single-labeled"):
        before = before_q["final_counts"].get(provenance, 0)
        after = after_q["final_counts"].get(provenance, 0)
        if before != after:
            lines.append(
                f"Final provenance {provenance}: {before} -> {after} "
                f"({_signed(after - before)})"
            )
        batch_delta["final_counts"][provenance] = after - before
    if detection:
        for label in batch["label_set"]:
            before = (before_q["final_box_counts_by_label"] or {}).get(label, 0)
            after = (after_q["final_box_counts_by_label"] or {}).get(label, 0)
            lines.append(
                f"Final boxes `{label}`: {before} -> {after} "
                f"({_signed(after - before)})"
            )
            batch_delta["per_label_final"][label] = after - before
    else:
        for label in batch["label_set"]:
            before = (before_q["per_label_final"] or {}).get(label, 0)
            after = (after_q["per_label_final"] or {}).get(label, 0)
            lines.append(
                f"Final label `{label}`: {before} -> {after} "
                f"({_signed(after - before)})"
            )
            batch_delta["per_label_final"][label] = after - before
    for title, before_a, after_a in (
        ("original", before_q["original"], after_q["original"]),
        ("current", before_q, after_q),
    ):
        if detection:
            lines.append(
                f"Agreement {title}: {DETECTION_AGREEMENT_NOTE} "
                f"Exact box-set match "
                f"{before_a['exact_box_set_matched']}/"
                f"{before_a['exact_box_set_compared']} -> "
                f"{after_a['exact_box_set_matched']}/"
                f"{after_a['exact_box_set_compared']} (delta 0)"
            )
            continue
        lines.append(
            f"Agreement {title} raw: "
            f"{_fmt_rate(before_a['raw_agreed'], before_a['raw_compared'])}"
            f" -> "
            f"{_fmt_rate(after_a['raw_agreed'], after_a['raw_compared'])}"
            " (delta 0)"
        )
        before_pairs = {
            (p["labeler_a"], p["labeler_b"]): p for p in before_a["pairwise"]
        }
        for pair in after_a["pairwise"]:
            before_pair = before_pairs.get((pair["labeler_a"], pair["labeler_b"]), pair)
            lines.append(
                f"Agreement {title} kappa {pair['labeler_a']} vs "
                f"{pair['labeler_b']}: "
                f"{_fmt_measure(before_pair['kappa'], before_pair['compared'])}"
                f" -> {_fmt_measure(pair['kappa'], pair['compared'])} "
                "(delta 0)"
            )
        lines.append(
            f"Agreement {title} alpha "
            f"{_fmt_measure(before_a['alpha'], before_a['raw_compared'])}"
            f" -> "
            f"{_fmt_measure(after_a['alpha'], after_a['raw_compared'])} "
            "(delta 0)"
        )
    for title, before_profiles, after_profiles in (
        ("original", before_q["per_labeler_original"], after_q["per_labeler_original"]),
        ("current", before_q["per_labeler"], after_q["per_labeler"]),
    ):
        before_by_name = {p["name"]: p for p in before_profiles}
        for profile in after_profiles:
            before_profile = before_by_name.get(profile["name"], profile)
            if detection:
                lines.append(
                    f"{profile['name']} profile {title}: "
                    f"{DETECTION_FINAL_MATCH_NOTE}; final box sets "
                    f"decided {before_q['final_box_sets_decided']} -> "
                    f"{after_q['final_box_sets_decided']}"
                )
                continue
            lines.append(
                f"{profile['name']} profile {title} matched final: "
                f"{before_profile['matched_final']}/"
                f"{before_profile['compared_with_final']} -> "
                f"{profile['matched_final']}/"
                f"{profile['compared_with_final']}"
            )
            if title == "current":
                batch_delta["profiles"][profile["name"]] = {
                    "matched_final": (
                        profile["matched_final"] - before_profile["matched_final"]
                    ),
                    "compared_final": (
                        profile["compared_with_final"]
                        - before_profile["compared_with_final"]
                    ),
                }
    for label in sorted(
        set(before_m["totals"]["per_label_final"])
        | set(after_m["totals"]["per_label_final"])
    ):
        before = before_m["totals"]["per_label_final"].get(label, 0)
        after = after_m["totals"]["per_label_final"].get(label, 0)
        lines.append(
            f"Month final label `{label}`: {before} -> {after} "
            f"({_signed(after - before)})"
        )
        month_delta["per_label_final"][label] = after - before
    for provenance in ("agreed", "adjudicated", "single-labeled"):
        before = before_m["totals"]["final_counts"].get(provenance, 0)
        after = after_m["totals"]["final_counts"].get(provenance, 0)
        if before != after:
            lines.append(
                f"Month final provenance {provenance}: {before} -> "
                f"{after} ({_signed(after - before)})"
            )
        month_delta["final_counts"][provenance] = after - before
    before_people = {p["name"]: p for p in before_m["per_labeler"]}
    for person in after_m["per_labeler"]:
        before_person = before_people.get(person["name"], person)
        if detection:
            lines.append(
                f"Month {person['name']} profile: {DETECTION_FINAL_MATCH_NOTE}"
            )
        else:
            lines.append(
                f"Month {person['name']} matched final: "
                f"{before_person['matched_final']}"
                f"/{before_person['compared_final']} -> "
                f"{person['matched_final']}/{person['compared_final']}"
            )
        month_delta["profiles"][person["name"]] = {
            "matched_final": (person["matched_final"] - before_person["matched_final"]),
            "compared_final": (
                person["compared_final"] - before_person["compared_final"]
            ),
        }
    return {
        "lines": lines,
        "batch_delta": batch_delta,
        "month_delta": month_delta,
        "period": {"start": period[0], "end": period[1]},
    }


def _validate_correction(
    store: ExportStore,
    item_id: int,
    new_annotations: list[Annotation],
    new_fact: str | None,
    reason: str | None,
    corrected_by: str | None,
) -> tuple[ItemRow, BatchRow, AdminItemStateRow, list[Annotation], str, str, str]:
    item = store.get_item(item_id)
    if not item:
        raise StoreError("task not found")
    batch = store.get_batch(item["batch_id"])
    if batch is None:
        raise StoreError("batch not found; nothing was changed")
    check_no_control_chars(new_fact or "", "new fact", allow_newlines=True)
    check_no_control_chars(reason or "", "correction reason", allow_newlines=True)
    check_no_control_chars(corrected_by or "", "who corrects this final")
    new_fact = (new_fact or "").strip()
    reason = (reason or "").strip()
    corrected_by = (corrected_by or "").strip()
    if not new_fact:
        raise StoreError(
            "write the new fact behind this correction; nothing was changed"
        )
    if not reason:
        raise StoreError(
            "write why the old final is being corrected; nothing was changed"
        )
    if not corrected_by:
        raise StoreError("name who corrects this final; nothing was changed")
    if len(corrected_by) > 300:
        raise StoreError(
            f"who corrects this final is {len(corrected_by)} "
            "characters; the limit is 300; shorten it; "
            "nothing was changed"
        )
    for text, what in ((new_fact, "new fact"), (reason, "reason")):
        if len(text) > 50000:
            raise StoreError(
                f"correction {what} is {len(text)} characters; "
                "the limit is 50000; shorten it; "
                "nothing was changed"
            )
    if not store.list_deliveries(batch["id"]):
        raise StoreError(
            "this batch has not been delivered yet, so there is no "
            "frozen version to correct beside; adjudicate and "
            "deliver first"
        )
    copied: list[Annotation] = []
    for ann in new_annotations:
        copied_entry: Annotation = {"label": ann["label"]}
        if "bbox" in ann:
            copied_entry["bbox"] = ann["bbox"]
        if "coord" in ann:
            copied_entry["coord"] = ann["coord"]
        copied.append(copied_entry)
    new_annotations = store._validate_submission_annotations(batch, item, copied)
    state = store.item_state(item_id)
    previous_final = state["final"]
    # Only a final frozen in the current delivery version can be
    # corrected. A blank/excluded-as-unfinished task, or a final
    # decided after that version was frozen, was never delivered:
    # correcting it would invent a final beside the frozen files,
    # bypassing adjudication/accept-single. Finish it through the
    # normal path and deliver a new version first.
    current = store.current_delivery_version(batch["id"])
    frozen = current["snapshot"].get("signature") if current else None
    if isinstance(frozen, list):
        entry = next(
            (
                e
                for e in frozen
                if isinstance(e, dict) and e.get("external_id") == item["external_id"]
            ),
            None,
        )
        delivered = bool(
            entry
            and not entry.get("excluded")
            and (entry.get("final_label") is not None or entry.get("final_annotations"))
        )
    else:
        delivered = bool(previous_final) and not state.get("exclusion")
    if not delivered:
        raise StoreError(
            f"task {item['external_id']} has no delivered final "
            "in the current delivery version to correct; it was "
            "never delivered (blank, excluded, or finished after "
            "that version was frozen). Adjudicate or accept it "
            "and deliver a new version first; "
            "nothing was changed"
        )
    if previous_final:

        def signature(
            annotations: Sequence[Annotation],
        ) -> list[tuple[str, tuple[float, ...] | None, str | None]]:
            return sorted(
                (
                    a["label"],
                    tuple(a.get("bbox") or ()) or None,
                    a.get("coord"),
                )
                for a in annotations
            )

        if signature(previous_final["annotations"]) == signature(new_annotations):
            raise StoreError(
                "that is the same final as the delivered one; nothing was changed"
            )
    return item, batch, state, new_annotations, new_fact, reason, corrected_by
