"""Agreement/profile computation split from store_quality.py; behavior unchanged."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Literal, TypedDict

from . import metrics
from .span_agreement import (
    Comparison,
    Span,
    SpanAgreementRow,
    span_agreement,
    span_offsets,
)
from .store_batches_types import ItemRow
from .store_common import _coincidence
from .store_work_submit import StoredAnnotation
from .store_work_submit_types import HistoryRow as HistoryRow
from .store_work_submit_types import (
    OpenReworkRow,
    _AssignmentBase,
    _SubmissionBase,
)

SubmissionsKey = Literal["active_submissions", "all_submissions"]
AnnotationsKey = Literal["annotations", "original_annotations"]
LabelKey = Literal["label", "original_label"]


class SubmissionRow(_SubmissionBase):
    """One submission in a task state, with its original answer."""

    labeler_name: str
    history: list[HistoryRow]
    original_label: str | None
    original_annotations: list[StoredAnnotation]


class AssignmentRow(_AssignmentBase):
    """One assignment in a task state, with its submission if any."""

    labeler_name: str
    submission: SubmissionRow | None
    open_rework: OpenReworkRow | None


def assignment_submissions(
    assignments: Sequence[AssignmentRow],
) -> tuple[list[SubmissionRow], list[SubmissionRow], list[AssignmentRow]]:
    """Split a task's assignments into (all submissions, the active
    ones, the still-open assignments), in assignment order. The
    per-task state and the whole-batch report read the same split."""
    all_submissions = [
        assignment["submission"]
        for assignment in assignments
        if assignment["submission"] is not None
    ]
    active = [s for s in all_submissions if s["status"] == "active"]
    open_assignments = [a for a in assignments if a["status"] in ("pending", "rework")]
    return all_submissions, active, open_assignments


class CancelledRow(TypedDict):
    """One cancelled annotation in a task state."""

    id: int
    item_id: int
    labeler_id: int
    created_at: str
    labeler_name: str


class FinalRow(TypedDict):
    """The final label of a task, with its provenance."""

    label: str | None
    annotations: list[StoredAnnotation]
    provenance: str
    reason: str | None
    by: str | None


class AdjudicationRow(TypedDict):
    """One adjudications row, final_annotations_json read back."""

    id: int
    item_id: int
    final_label: str | None
    reason: str
    adjudicator: str
    created_at: str
    updated_at: str
    final_annotations: list[StoredAnnotation]


class AcceptedSingleRow(TypedDict):
    """One accepted_singles row."""

    item_id: int
    accepted_by: str
    reason: str
    created_at: str


class ExclusionRow(TypedDict):
    """One exclusions row."""

    item_id: int
    reason: str
    excluded_by: str
    created_at: str


class ItemStateBase(TypedDict):
    """One task's state beside the task itself."""

    assignments: list[AssignmentRow]
    active_submissions: list[SubmissionRow]
    all_submissions: list[SubmissionRow]
    open_assignments: list[AssignmentRow]
    adjudication: AdjudicationRow | None
    accepted_single: AcceptedSingleRow | None
    cancelled: list[CancelledRow]
    exclusion: ExclusionRow | None
    final: FinalRow | None
    no_final_reason: str | None


class ItemStateRow(ItemStateBase):
    """One task's state (store._item_states row)."""

    item: ItemRow


class ConfusionCount(TypedDict):
    """One A-vs-B pair count in a pairwise agreement row."""

    a: str
    b: str
    count: int


class PairAgreementRow(TypedDict):
    """One labeler pair's counts and agreement measures."""

    labeler_a: str
    labeler_b: str
    compared: int
    agreed: int
    disagreed: int
    raw_agreement: float | None
    kappa: float | None
    scotts_pi: float | None
    brennan_prediger: float | None
    gwet_ac1: float | None


class PairwiseRow(PairAgreementRow):
    """One labeler pair's agreement row with its label counts."""

    confusion: list[ConfusionCount]
    pair_counts: list[ConfusionCount]


class AgreementRow(TypedDict):
    """Agreement counts for one answer set (current or original)."""

    task_type: str
    double_finished: int
    exact_box_set_compared: int
    exact_box_set_matched: int
    raw_agreed: int
    raw_compared: int
    raw_agreement: float | None
    pairwise: list[PairwiseRow]
    alpha: float | None
    coincidence: dict[str, dict[str, float]]
    disagreements: list[ItemStateRow]
    span_agreement: SpanAgreementRow


class ProfileErrorRow(TypedDict):
    """One task a labeler got wrong against the final label."""

    item_id: int
    external_id: str
    assignment_id: int
    chose: str
    final: str
    provenance: str


class ProfileConfusionRow(TypedDict):
    """One chose-vs-final count in a labeler profile."""

    final: str
    chose: str
    count: int
    task_ids: list[str]


class LabelerProfileRow(TypedDict):
    """One labeler's counts (store._profiles row)."""

    labeler_id: int
    name: str
    assigned: int
    submitted: int
    pending: int
    rework: int
    cancelled: int
    compared_with_final: int
    matched_final: int
    compared_with_adjudicated: int
    matched_adjudicated: int
    confusion: list[ProfileConfusionRow]
    errors: list[ProfileErrorRow]
    match_rate: float | None
    final_match_computed: bool


class _ProfileBuilder(TypedDict):
    """A labeler profile while it is still being counted."""

    labeler_id: int
    name: str
    assigned: int
    submitted: int
    pending: int
    rework: int
    cancelled: int
    compared_with_final: int
    matched_final: int
    compared_with_adjudicated: int
    matched_adjudicated: int
    confusion: Counter[tuple[str, str]]
    errors: list[ProfileErrorRow]


def _submissions_of(
    state: ItemStateRow, submissions_key: SubmissionsKey
) -> list[SubmissionRow]:
    return state[submissions_key]


def _label_of(submission: SubmissionRow, label_key: LabelKey) -> str | None:
    return submission[label_key]


def _spans_of(annotations: Sequence[StoredAnnotation]) -> list[Span]:
    """Stored annotations that carry text-span offsets, as spans."""
    spans: list[Span] = []
    for ann in annotations:
        offsets = span_offsets(ann.get("extra") or {})
        if offsets is not None and 0 <= offsets[0] <= offsets[1]:
            spans.append((ann["label"], offsets[0], offsets[1]))
    return spans


class StoreQualityAgreementMixin:
    if TYPE_CHECKING:
        # Provided by the host store class this mixin is combined into.
        @staticmethod
        def _answers_equal(
            submissions: Sequence[SubmissionRow],
            annotations_key: str = "annotations",
        ) -> bool: ...

    # --------------------------------------------------------------- quality

    def _agreement(
        self,
        states: Sequence[ItemStateRow],
        submissions_key: SubmissionsKey,
        label_key: LabelKey,
        task_type: str,
        labelers: Mapping[int, str],
        categories: int = 0,
    ) -> AgreementRow:
        pair_data: dict[tuple[int, int], list[tuple[str, str]]] = {}
        span_comparisons: list[Comparison] = []
        units: list[list[str]] = []
        disagreements: list[ItemStateRow] = []
        double_finished = 0
        exact_box_set_compared = 0
        exact_box_set_matched = 0
        annotations_key: AnnotationsKey = (
            "original_annotations" if label_key == "original_label" else "annotations"
        )
        for state in states:
            subs = _submissions_of(state, submissions_key)
            if len(subs) >= 2:
                double_finished += 1
                units.append(
                    [
                        label
                        for label in (_label_of(s, label_key) for s in subs)
                        if label is not None
                    ]
                )
                labels = [_label_of(s, label_key) for s in subs]
                if task_type == "detection":
                    # Exact box-set equality only, labelled as such;
                    # it is not an agreement measure and claims no
                    # box-match rule.
                    exact_box_set_compared += 1
                    if self._answers_equal(subs, annotations_key):
                        exact_box_set_matched += 1
                if len(set(labels)) > 1 or (
                    task_type == "detection"
                    and not self._answers_equal(subs, annotations_key)
                ):
                    disagreements.append(state)
            for i, sub_a in enumerate(subs):
                for sub_b in subs[i + 1 :]:
                    span_comparisons.append(
                        (
                            sub_a["labeler_name"],
                            _spans_of(sub_a[annotations_key]),
                            sub_b["labeler_name"],
                            _spans_of(sub_b[annotations_key]),
                        )
                    )
                    label_a = _label_of(sub_a, label_key)
                    label_b = _label_of(sub_b, label_key)
                    if label_a is None or label_b is None:
                        continue
                    key = (
                        min(sub_a["labeler_id"], sub_b["labeler_id"]),
                        max(sub_a["labeler_id"], sub_b["labeler_id"]),
                    )
                    pairs = pair_data.setdefault(key, [])
                    if key[0] == sub_a["labeler_id"]:
                        pairs.append((label_a, label_b))
                    else:
                        pairs.append((label_b, label_a))
        pairwise: list[PairwiseRow] = []
        total_agreed = total_compared = 0
        for (a_id, b_id), pairs in sorted(pair_data.items()):
            agreed, compared = metrics.raw_agreement(pairs)
            total_agreed += agreed
            total_compared += compared
            confusion = Counter(pairs)
            pairwise.append(
                {
                    "labeler_a": labelers.get(a_id, str(a_id)),
                    "labeler_b": labelers.get(b_id, str(b_id)),
                    "compared": compared,
                    "agreed": agreed,
                    "disagreed": compared - agreed,
                    "raw_agreement": agreed / compared if compared else None,
                    "kappa": metrics.cohens_kappa(pairs),
                    "scotts_pi": metrics.scotts_pi(pairs),
                    "brennan_prediger": metrics.brennan_prediger(pairs, categories),
                    "gwet_ac1": metrics.gwet_ac1(pairs, categories),
                    "confusion": [
                        {"a": a, "b": b, "count": n}
                        for (a, b), n in sorted(confusion.items())
                        if a != b
                    ],
                    "pair_counts": [
                        {"a": a, "b": b, "count": n}
                        for (a, b), n in sorted(confusion.items())
                    ],
                }
            )
        return {
            "task_type": task_type,
            "double_finished": double_finished,
            "exact_box_set_compared": exact_box_set_compared,
            "exact_box_set_matched": exact_box_set_matched,
            "raw_agreed": total_agreed,
            "raw_compared": total_compared,
            "raw_agreement": (
                total_agreed / total_compared if total_compared else None
            ),
            "pairwise": pairwise,
            "alpha": (
                metrics.krippendorff_alpha_nominal(units)
                if task_type == "classification"
                else None
            ),
            # Sufficient statistics so a parent period recomputes
            # alpha/kappa from issued children exactly, never by
            # averaging child rates and never from live answers.
            "coincidence": _coincidence(units) if task_type == "classification" else {},
            "disagreements": disagreements,
            "span_agreement": span_agreement(span_comparisons),
        }

    def _profiles(
        self,
        states: Sequence[ItemStateRow],
        submissions_key: SubmissionsKey,
        label_key: LabelKey,
        labelers: Mapping[int, str],
        task_type: str = "classification",
    ) -> list[LabelerProfileRow]:
        profiles: dict[int, _ProfileBuilder] = {}

        def profile(labeler_id: int) -> _ProfileBuilder:
            return profiles.setdefault(
                labeler_id,
                {
                    "labeler_id": labeler_id,
                    "name": labelers.get(labeler_id, str(labeler_id)),
                    "assigned": 0,
                    "submitted": 0,
                    "pending": 0,
                    "rework": 0,
                    "cancelled": 0,
                    "compared_with_final": 0,
                    "matched_final": 0,
                    "compared_with_adjudicated": 0,
                    "matched_adjudicated": 0,
                    "confusion": Counter(),
                    "errors": [],
                },
            )

        for state in states:
            for assignment in state["assignments"]:
                p = profile(assignment["labeler_id"])
                p["assigned"] += 1
                if assignment["status"] == "submitted":
                    p["submitted"] += 1
                elif assignment["status"] == "pending":
                    p["pending"] += 1
                elif assignment["status"] == "rework":
                    p["rework"] += 1
            for cancelled in state["cancelled"]:
                profile(cancelled["labeler_id"])["cancelled"] += 1
            final = state["final"]
            # Match against final is measured on agreed/adjudicated tasks.
            # An accepted single label matches its only labeler by
            # construction and would inflate the denominator.
            if (
                final
                and final["label"] is not None
                and final["provenance"] != "single-labeled"
            ):
                final_label = final["label"]
                for sub in _submissions_of(state, submissions_key):
                    chosen = _label_of(sub, label_key)
                    if chosen is None:
                        continue
                    p = profile(sub["labeler_id"])
                    p["compared_with_final"] += 1
                    if chosen == final_label:
                        p["matched_final"] += 1
                    else:
                        p["confusion"][(final_label, chosen)] += 1
                        p["errors"].append(
                            {
                                "item_id": state["item"]["id"],
                                "external_id": state["item"]["external_id"],
                                "assignment_id": sub["assignment_id"],
                                "chose": chosen,
                                "final": final_label,
                                "provenance": final["provenance"],
                            }
                        )
                    if final["provenance"] == "adjudicated":
                        p["compared_with_adjudicated"] += 1
                        if chosen == final_label:
                            p["matched_adjudicated"] += 1
        per_labeler: list[LabelerProfileRow] = []
        for builder in sorted(profiles.values(), key=lambda p: p["name"]):
            task_ids: dict[tuple[str, str], list[str]] = {}
            for error in builder["errors"]:
                task_ids.setdefault((error["final"], error["chose"]), []).append(
                    error["external_id"]
                )
            per_labeler.append(
                {
                    "labeler_id": builder["labeler_id"],
                    "name": builder["name"],
                    "assigned": builder["assigned"],
                    "submitted": builder["submitted"],
                    "pending": builder["pending"],
                    "rework": builder["rework"],
                    "cancelled": builder["cancelled"],
                    "compared_with_final": builder["compared_with_final"],
                    "matched_final": builder["matched_final"],
                    "compared_with_adjudicated": builder["compared_with_adjudicated"],
                    "matched_adjudicated": builder["matched_adjudicated"],
                    "confusion": [
                        {
                            "final": final,
                            "chose": chose,
                            "count": n,
                            "task_ids": task_ids.get((final, chose), []),
                        }
                        for (final, chose), n in sorted(builder["confusion"].items())
                    ],
                    "errors": builder["errors"],
                    "match_rate": (
                        builder["matched_final"] / builder["compared_with_final"]
                        if builder["compared_with_final"]
                        else None
                    ),
                    # For boxes the match fields above stay at their empty
                    # values; this flag is what says they were not computed,
                    # rather than measured as zero against existing finals.
                    "final_match_computed": task_type != "detection",
                }
            )
        return per_labeler
