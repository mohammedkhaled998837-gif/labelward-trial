"""Types for the delivery file formats (export_formats).

The shapes are the store rows those exports read: a batch, its items,
each item's final label and annotations, and the per-task state the
quality report carries. Naming them here checks the export contract
instead of assuming it. Behavior unchanged.
"""

from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

# A JSON value as it appears in imported metadata and annotation extras:
# read back from the source file, written back out unchanged.
JsonValue = (
    str | int | float | bool | None | Sequence["JsonValue"] | Mapping[str, "JsonValue"]
)


class Batch(TypedDict, total=False):
    """One batch row (store.get_batch), fields the exports read."""

    id: int
    name: str
    task_type: str
    label_set: list[str]
    created_at: str
    label_from_name: str | None
    recorded_date: str | None


class Item(TypedDict):
    """One task row (store.list_items), fields the exports read."""

    external_id: str
    text: str | None
    image: str | None
    width: int | None
    height: int | None
    metadata: dict[str, JsonValue]


class FinalAnnotation(TypedDict, total=False):
    """One annotation of a final label; boxes carry bbox/coord/extra."""

    label: str
    bbox: list[float] | None
    coord: str | None
    extra: dict[str, JsonValue] | None


class FinalLabel(TypedDict):
    """The final label of a task, as _final_label records it."""

    label: str | None
    provenance: str
    reason: str | None
    by: str | None
    annotations: list[FinalAnnotation]


class OpenAssignment(TypedDict):
    """An assignment still open (pending or rework)."""

    status: str


class Exclusion(TypedDict):
    """A recorded decision to exclude a task from delivery."""

    reason: str
    excluded_by: str


class Submission(TypedDict):
    """One submission, fields the delivery formats read."""

    labeler_id: int
    labeler_name: str


class TaskState(TypedDict):
    """Per-task state in the quality report (store.quality states)."""

    item: Item
    final: FinalLabel | None
    open_assignments: list[OpenAssignment]
    exclusion: Exclusion | None
    no_final_reason: str | None
    all_submissions: list[Submission]


class AgreementReport(TypedDict, total=False):
    """Agreement measures (store._agreement), spread into quality."""

    task_type: str
    double_finished: int
    exact_box_set_compared: int
    exact_box_set_matched: int
    raw_agreed: int
    raw_compared: int
    raw_agreement: float | None
    pairwise: list[dict[str, Any]]
    alpha: float | None
    coincidence: dict[str, Any]
    disagreements: list[dict[str, Any]]


class QualityReport(AgreementReport, total=False):
    """The quality report (store.quality).

    Fields the delivery formats and quality export read are named;
    the nested agreement/instruction/rework shapes keep dict[str, Any]
    until the export_quality group types them precisely.
    """

    batch: Batch
    instructions: dict[str, Any]
    items_total: int
    states: list[TaskState]
    original: AgreementReport
    per_labeler: list[dict[str, Any]]
    per_labeler_original: list[dict[str, Any]]
    final_counts: dict[str, int]
    final_total: int
    no_final_counts: dict[str, int]
    per_label_final: dict[str, int] | None
    final_box_counts_by_label: dict[str, int] | None
    final_box_provenance: dict[str, int] | None
    final_box_sets_decided: int | None
    rework: list[dict[str, Any]]
    open_rework: list[dict[str, Any]]
    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int
    single_labeled_tasks: list[dict[str, Any]]
    adjudications: list[dict[str, Any]]
    corrections: list[dict[str, Any]]
    delivery_versions: list[dict[str, Any]]
    current_delivery_version: int | None
