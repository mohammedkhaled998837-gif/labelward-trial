"""Shared helpers for the export modules: slugs, measure formatting,
original-answer metadata, and answer text."""

import re
from collections.abc import Sequence

from .export_formats_types import JsonValue
from .store_batches_types import BatchRow, ItemRow
from .store_common import Annotation
from .store_quality_agreement import ItemStateRow


def _slug(batch: BatchRow) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", batch["name"]).strip("-").lower()
    return slug or f"batch-{batch['id']}"


def _fmt_rate(agreed: int, compared: int) -> str:
    if not compared:
        return "not measurable (0 compared)"
    return f"{agreed}/{compared} = {agreed / compared:.4f}"


def _fmt_measure(value: float | None, compared: int) -> str:
    if value is None:
        if not compared:
            return "undefined (no double-labeled tasks finished by both)"
        return (
            "undefined (no variation: the chance-agreement term is 1, "
            f"over {compared} compared tasks)"
        )
    return f"{value:.4f}"


def _json_value(value: object) -> JsonValue:
    """One stored metadata value as JSON: it was read from JSON at
    import, so this only names the shape; anything else is written
    as its text instead of failing the export."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    return str(value)


def _original_metadata(item: ItemRow) -> dict[str, JsonValue]:
    return {
        k: _json_value(v)
        for k, v in item["metadata"].items()
        if not k.endswith("_iso") and not k.endswith("_read_as")
    }


def _final_by_labeler_id(state: ItemStateRow) -> tuple[int, str]:
    final = state["final"]
    if final is None:
        return 0, ""
    final_by = final["by"] or ""
    if final["provenance"] == "adjudicated":
        return 0, final_by
    # Only standing submissions can have made the final: a withdrawn
    # namesake whose name is a substring of a standing labeler's
    # ("Mona" inside "Mona Lisa, Sara") must not be credited.
    standing = [sub for sub in state["all_submissions"] if sub["status"] != "withdrawn"]
    names = final_by.split(", ")
    for sub in standing:
        if sub["labeler_name"] in names:
            return sub["labeler_id"], sub["labeler_name"]
    if standing:
        sub = standing[0]
        return sub["labeler_id"], sub["labeler_name"]
    return 0, final_by


def _answer_text(annotations: Sequence[Annotation] | None) -> str:
    if not annotations:
        return "not recorded"
    return "; ".join(
        f"{ann['label']} {ann.get('bbox')} {ann.get('coord') or ''}".strip()
        if ann.get("bbox")
        else f"`{ann['label']}`"
        for ann in annotations
    )


def _signed(delta: int) -> str:
    return f"+{delta}" if delta > 0 else str(delta)
