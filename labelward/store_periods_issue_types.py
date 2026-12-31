"""Row shapes for issuing/withdrawing period reports.

The TypedDicts name the issued-period row (checked against
store_core_schema), the period view and snapshot totals the issue
path reads, and the frozen payload it writes. Older issued child
snapshots may lack the optional totals fields, as the .get reads in
the issue path already assumed. Behavior unchanged.
"""

from typing import TypedDict

from .store_periods_split import SplitRow


class ChildVersionRow(TypedDict):
    """One issued child version a period report is built from."""

    level: str
    period: str
    version_no: int
    report_id: int


class PairCountRow(TypedDict):
    """One A-vs-B pair count in a pooled pairwise row."""

    a: str
    b: str
    count: int


class _PairwisePooledBase(TypedDict):
    labeler_a: str
    labeler_b: str
    compared: int
    agreed: int
    disagreed: int
    raw_agreement: float | None
    kappa: float | None
    confusion: list[PairCountRow]


class PairwisePooledRow(_PairwisePooledBase, total=False):
    """One labeler pair's pooled agreement; pair_counts is the
    sufficient statistic older issued children may lack."""

    pair_counts: list[PairCountRow]


class PooledRow(TypedDict, total=False):
    """The pooled-agreement summary a period snapshot carries.
    Every field is optional because an older issued child may
    lack the sufficient statistics (coincidence/pair_counts);
    the merge path names that case instead of borrowing live
    numbers."""

    task_type: str
    double_finished: int
    raw_agreed: int
    raw_compared: int
    raw_agreement: float | None
    pairwise: list[PairwisePooledRow]
    alpha: float | None
    coincidence: dict[str, dict[str, float]]
    exact_box_set_compared: int
    exact_box_set_matched: int


class SnapshotBatchRow(TypedDict):
    """One batch row a period snapshot carries so a later delta
    line can name the new batch that moved it."""

    batch_id: int
    name: str
    recorded_date: str
    task_type: str
    project_name: str | None
    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    final_total: int
    delivery_versions: int
    final_counts: dict[str, int]
    per_label_final: dict[str, int]


class SnapshotReworkEventRow(TypedDict):
    """One send-back event a period snapshot carries for delta
    causes."""

    id: int
    batch_id: int
    external_id: str
    labeler_name: str
    sent_date: str
    resolved_date: str | None
    outcome: str


class _CorrectionRowBase(TypedDict):
    """One delivered-final correction as a period snapshot lists
    it (the final_corrections fields the delta lines name, plus
    the batch name the month aggregate adds)."""

    batch_name: str
    external_id: str
    previous_label: str | None
    new_label: str | None
    new_fact: str
    reason: str
    corrected_by: str
    status: str


class CorrectionRow(_CorrectionRowBase, total=False):
    previous_provenance: str | None
    diff: dict[str, object]


class PeriodLabelerRow(TypedDict):
    """One labeler's matched/compared counts in period totals."""

    matched_final: int
    compared_final: int
    matched_final_original: int
    compared_final_original: int
    status: str


class _SnapshotTotalsBase(TypedDict):
    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    final_total: int
    delivery_versions: int
    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int
    final_counts: dict[str, int]
    per_label_final: dict[str, int]
    per_labeler: dict[str, PeriodLabelerRow]


class SnapshotTotals(_SnapshotTotalsBase, total=False):
    """One period snapshot's totals (live or issued-child)."""

    detection_batches: int
    batches: list[str]
    batch_ids: list[int]
    pooled_original: PooledRow | None
    pooled_current: PooledRow | None
    pooled_note: str | None
    corrections: list[CorrectionRow]
    project_split: list[SplitRow] | None
    batch_rows: list[SnapshotBatchRow]
    correction_keys: list[list[str | None]]
    rework_events: list[SnapshotReworkEventRow]


class DeltaLineRow(TypedDict):
    """One then/now/delta line against the issued children."""

    measure: str
    then: int
    now: int
    delta: int
    cause: str


class IssuedPeriodRow(TypedDict):
    """One issued_period_reports row as _issued_row returns it:
    totals_json/child_versions_json read back as totals/
    child_versions, plus the hash check."""

    id: int
    level: str
    period_start: str
    period_end: str
    fiscal_start_month: int | None
    version_no: int
    status: str
    issuer: str
    issued_date: str
    issued_at: str
    note: str | None
    reason: str | None
    child_versions: list[ChildVersionRow]
    totals: SnapshotTotals
    report_md: bytes
    report_json: bytes
    md_sha256: str
    json_sha256: str
    supersedes_id: int | None
    withdrawn_by: str | None
    withdrawn_at: str | None
    withdraw_reason: str | None
    hash_ok: bool


class PeriodViewRow(TypedDict):
    """The store.period_view aggregate the issue path reads."""

    level: str
    period: str
    start: str
    end: str
    fiscal_start_month: int | None
    missing_children: list[str]
    child_versions: list[ChildVersionRow]
    issued: IssuedPeriodRow | None
    then: SnapshotTotals | None
    now: SnapshotTotals
    delta_lines: list[DeltaLineRow]
    built_on_withdrawn: list[str]


class IssuePayload(TypedDict):
    """The frozen report_json payload written at issue."""

    level: str
    period: str
    start: str
    end: str
    version_no: int
    fiscal_start_month: int | None
    belonging_rule: str
    issuer: str
    issued_date: str
    issue_date_warning: str | None
    note: str | None
    reason: str | None
    child_versions: list[ChildVersionRow]
    totals: dict[str, object]
    now_totals: dict[str, object]
    delta_lines: list[DeltaLineRow]
